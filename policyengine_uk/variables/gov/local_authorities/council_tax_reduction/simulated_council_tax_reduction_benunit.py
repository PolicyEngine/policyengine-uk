from functools import wraps

from policyengine_uk.model_api import *
from policyengine_uk.utils.assessed_esa_award import assessed_award_weeks
from policyengine_uk.utils.capital_valuation import (
    exact_amount as exact_capital,
    exact_total,
    round_to_penny,
)
from policyengine_uk.utils.part_2_capital import (
    part_2_capital_total,
    pension_credit_supplies_capital,
)
from policyengine_uk.utils.single_precision import exact_amount, exact_pence
from policyengine_uk.utils.uc_september import (
    APRIL_TO_AUGUST,
    PERIODS,
    calendar_periods,
    september_parts,
    weighted_amount,
)
from policyengine_uk.variables.gov.dwp.housing_benefit.non_dep_deduction._non_dependants import (
    FAMILY_GROSS_INCOME_BENEFITS,
    has_earned_income,
    is_on_legacy_income_related_benefit,
    universal_credit_award,
)
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction._suspended_floor import (
    add_suspended_floor_months,
)
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.config import (
    is_england_pensioner_scheme,
    is_newham_working_age,
    is_scotland_scheme,
    is_wales_scheme,
    uses_pre_2022_scottish_ctr,
)
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.council_tax_reduction_joint_liability_share import (
    is_full_time_ctr_student,
)
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.working_age._applicant import (
    working_age_adult_premium_conditions,
    working_age_couple,
    working_age_child,
)
from policyengine_uk.variables.household.income.pays_rent_to_householder import (
    household_total_over_families,
)

LOCAL_COUNCIL_TAX_REDUCTION_VARIABLES = [
    "merton_council_tax_reduction",
    "kingston_upon_thames_council_tax_reduction",
    "newham_council_tax_reduction",
    "westminster_council_tax_reduction",
    "oxford_council_tax_reduction",
]


def _exact_share(share):
    """One over a whole number of people, in 64 bits. Any other share that was
    entered stays as it is."""
    stored = np.asarray(share, dtype=np.float32)
    people = np.maximum(np.round(1 / np.maximum(stored, 1e-6).astype(np.float64)), 1)
    return np.where((1 / people).astype(np.float32) == stored, 1 / people, stored)


def _exact_deductions(deductions):
    """Deductions are whole pence, or whole pence divided between the people
    who share the bill. Whole sixtieths of a penny cover up to six people."""
    pence = np.asarray(deductions, dtype=np.float64) * 100
    return exact_pence(deductions, np.round(pence * 60) / 60) / 100


def _responsible_for_placement(benunit, period, parameters):
    # SSI 2012/303 regs 4, 10 and 11. A placement can confer responsibility
    # without making the child a household member. Exclude care leavers.
    person = benunit.members
    leaving_care = (
        person("is_excluded_from_benefits_under_leaving_care_act", period)
        & ~person("is_child_for_child_benefit", period)
        & (
            person("age", period)
            < parameters(period).household.demographic.looked_after_child_age_limit
        )
    )
    return benunit.any(
        person("is_child_or_young_person_placed_with_family", period) & ~leaving_care
    )


def _scottish_student_conditions(benunit, period, parameters, working_age_scotland):
    """Regulation 20 of SSI 2021/249 and, before April 2022, SSI 2012/303."""
    if not working_age_scotland.any():
        return working_age_scotland, working_age_scotland, None
    person = benunit.members
    liable = person("council_tax_reduction_liable_person", period) & person(
        "is_council_tax_reduction_applicant_or_partner", period
    )
    # Enrolment alone says nothing about hours. Either liable partner can apply.
    student = person("is_in_full_time_education", period) & is_full_time_ctr_student(
        person, period
    )
    students_only = (
        working_age_scotland & benunit.any(liable) & ~benunit.any(liable & ~student)
    )
    if not students_only.any():
        return students_only, students_only, None

    disability, enhanced, severe, _ = working_age_adult_premium_conditions(
        benunit, period, parameters
    )
    # Schedule 1 para 12: individual awards can be entered without the
    # legacy disability flag. A non-dependant's award cannot qualify the family.
    disabled = (
        person("is_blind", period)
        | person("is_disabled_for_benefits", period)
        | (
            add(
                person,
                period,
                [
                    "pip",
                    "dla",
                    "adult_disability_payment",
                    "child_disability_payment",
                    "armed_forces_independence_payment",
                    "sda",
                    "war_pension_mobility_supplement",
                ],
            )
            > 0
        )
        | (
            (person("incapacity_benefit", period) > 0)
            & (person("incapacity_benefit_long_term", period) != 0)
        )
    )
    # Reg 20(3)(i): the year of the 21st birthday only counts on a
    # continuing course. Unknown entry age defaults to 1000.
    age = person("age", period)
    level = person("current_education", period)
    below_he = ~person("in_HE", period) & (
        person("in_FE", period)
        | (level == level.possible_values.UPPER_SECONDARY)
        | (level == level.possible_values.POST_SECONDARY)
    )
    start = person("age_started_or_accepted_current_education_or_training", period)
    # At 21 retain the award if the start of this course is unknown.
    started_before_21 = (start < 21) | (start == 1000)
    young = (
        person("is_child_for_child_benefit", period)
        | person("is_qualifying_young_person_for_child_benefit", period)
        | (below_he & ((age < 21) | ((age == 21) & started_before_21)))
    )
    # Reg 20(3)(e)-(f): either liable student can meet the duration test.
    # A full year after assessment qualifies. A year including the
    # assessment phase needs separate evidence of the 196 days.
    support, work_related, _ = assessed_award_weeks(person, period)
    long_spell = person("limited_capability_for_work_for_196_days", period) | (
        support + work_related >= WEEKS_IN_YEAR
    )
    placed = (
        benunit("is_single", period)
        & benunit.any(person("is_child_or_young_person_placed_with_family", period))
    ) | (
        uses_pre_2022_scottish_ctr(benunit, period, parameters)
        & _responsible_for_placement(benunit, period, parameters)
    )
    wtc_disability = (benunit("working_tax_credit", period) > 0) & (
        add(benunit, period, ["WTC_disabled_element", "WTC_severely_disabled_element"])
        > 0
    )
    family_exception = (
        benunit.any(working_age_child(person, period))
        | benunit("council_tax_reduction_universal_credit_award", period)
        | benunit("council_tax_reduction_relevant_income_based_benefit", period)
        | placed
        | disability
        | enhanced
        | severe
        | benunit.any(
            person("is_council_tax_reduction_applicant_or_partner", period) & disabled
        )
    )
    individual = young | long_spell
    exempt = family_exception | benunit.any(liable & individual)
    otherwise_excluded = students_only & ~exempt
    # Schedule 2 asks about the remaining occupants, including students
    # who are not liable for the bill. Keep family awards with the couple.
    excepted_student = student & (
        individual
        | disabled
        | is_on_legacy_income_related_benefit(person, period)
        | (
            person("is_claimant_or_partner", period)
            & benunit.project(family_exception | wtc_disability)
        )
    )
    return (
        otherwise_excluded & ~wtc_disability,
        otherwise_excluded & wtc_disability,
        excepted_student,
    )


def _student_second_adult_rate(benunit, period, parameters, excluded, excepted_student):
    """Reg 20(1) preserves the alternative maximum under reg 13 (formerly 14)."""
    person = benunit.members

    def total(values):
        return benunit.max(person.household.sum(values))

    # Reg 13(7)-(8): a rent payer bars the whole claim unless disregarded.
    disregarded = person("is_disregarded_for_council_tax_discount", period)
    rent = person("pays_rent_to_householder", period)

    # Identify second adults separately from their partners.
    claimant = benunit.project(excluded) & person(
        "is_council_tax_reduction_applicant_or_partner", period
    )
    student = person("is_in_full_time_education", period) & is_full_time_ctr_student(
        person, period
    )
    adult = (
        person("age", period)
        >= parameters(
            period
        ).gov.local_authorities.council_tax.discounts.resident_minimum_age
    ) & ~student
    no_lodger = total(adult & rent & ~disregarded) == 0
    other = (
        adult
        & ~claimant
        & ~person("council_tax_reduction_liable_person", period)
        & ~disregarded
    )

    present = no_lodger & (total(other) > 0)
    if not present.any():
        return benunit.empty_array()

    # Schedule 2 paras 1 and 3: ignore supported people's income. Include
    # a counted adult's partner even if disregarded, and family awards once.
    family = person("is_claimant_or_partner", period)
    uc = universal_credit_award(benunit, period)
    legacy = benunit("council_tax_reduction_relevant_income_based_benefit", period) | (
        benunit("pension_credit", period) > 0
    )
    qualifying_uc = (
        ~uses_pre_2022_scottish_ctr(benunit, period, parameters)
        & (uc > 0)
        & ~benunit.any(family & has_earned_income(person, period))
    )
    supported = (
        (family & benunit.project(legacy | qualifying_uc))
        | is_on_legacy_income_related_benefit(person, period)
        | person("is_on_pension_credit", period)
    )
    counted = other & ~supported
    families = benunit.any(family & counted)
    include = counted | (family & benunit.project(families) & ~supported)
    gross = total(
        include
        * exact_amount(person("council_tax_reduction_non_dep_gross_income", period))
    )
    gross += household_total_over_families(
        benunit,
        exact_amount(add(benunit, period, FAMILY_GROSS_INCOME_BENEFITS))
        + exact_amount(uc),
        families,
    )

    # Sch 2 gives the full rate where only students excluded by reg 20(2)
    # would remain without the supported second adults. Anyone else, such as
    # a second adult's child or an excepted student, rules it out.
    ctr = parameters(period).gov.local_authorities.scotland.council_tax_reduction
    limits = ctr.second_adult_rebate.income_limit
    rate = ctr.second_adult_rebate.rate
    excluded_student = student & ~excepted_student
    full = total(~(other & supported) & ~excluded_student) == 0
    # Schedule 2 para 4 takes the section 79 discount off only for the
    # full award. The household discount can lack a separately verified
    # student disregard. In that case count the students identified here.
    discount = benunit.household("council_tax_discount_rate", period)
    discounts = parameters(period).gov.local_authorities.council_tax.discounts
    residents = total(adult & ~disregarded)
    single = discounts.appropriate_percentage.scotland
    discount = where(
        (discount == 0) & (total(student & ~disregarded) > 0),
        single
        * where(residents == 0, discounts.all_disregarded_multiple, residents == 1),
        discount,
    )
    share = select(
        [
            full,
            total(counted) == 0,
            gross < limits.lower * WEEKS_IN_YEAR,
            gross < limits.upper * WEEKS_IN_YEAR,
        ],
        [
            rate.otherwise_only_students,
            rate.all_on_benefit,
            rate.below_lower,
            rate.below_upper,
        ],
        default=0,
    )
    # Express the award as a share of the entered bill, capped at that bill.
    return present * min_(1, share / where(full, 1, 1 - discount))


def _scottish_bands_e_to_h_reduction(
    benunit, period, parameters, liability, applicable_income, non_dep_deductions
):
    """Scotland's separate reduction for homes in bands E to H, before the
    capital limit. SSI 2021/249 regs 14 and 79(2) cover people under pension
    age, SSI 2012/319 regs 14A and 47(1A) pensioners, and SSI 2012/303 reg 14A
    people under pension age before April 2022."""
    ctr = parameters(period).gov.local_authorities.scotland.council_tax_reduction
    p = ctr.bands_e_to_h
    scotland = is_scotland_scheme(benunit.household("country", period))
    if not (p.in_effect and scotland.any()):
        return benunit.empty_array()

    # The most it can be is A - A / C less the non-dependant deductions. A is
    # the claim's share of the bill after discounts (reg 79(4)) and C depends
    # on the band. Bands A to D have no reduction of this kind.
    band = benunit.household("council_tax_band", period)
    bands = ("E", "F", "G", "H")
    divisor = select(
        [band == band.possible_values[name] for name in bands],
        [getattr(p.band_divisor, name) for name in bands],
        default=1,
    )
    maximum = liability - liability / divisor - non_dep_deductions

    pensioner = benunit("council_tax_reduction_pensioner", period)
    pre_2022 = uses_pre_2022_scottish_ctr(benunit, period, parameters)
    applicant_family = ~benunit("council_tax_reduction_head_applies_alone", period)
    # The lower threshold is for someone with no partner who is not
    # responsible for a child or young person. Under reg 10 of both 2012
    # schemes a person is responsible for a child who normally lives with
    # them, a foster child included, though reg 11 keeps that child out of the
    # household for the applicable amount. Reg 7(8) of the 2021 scheme says
    # that a foster carer is not responsible.
    # Both 2012 schemes exclude 16- and 17-year-olds covered by the
    # Leaving Care Act from "young person" (reg 4(2)(b)), even if placed.
    has_child = benunit(
        "is_responsible_for_child_or_young_person_for_council_tax_reduction", period
    ) | (
        (pensioner | pre_2022) & _responsible_for_placement(benunit, period, parameters)
    )
    threshold = where(
        applicant_family & (benunit("is_couple", period) | has_child),
        p.income_threshold.couple_or_with_children,
        p.income_threshold.single,
    )

    # Both reductions use the same income (SSI 2021/249 regs 38(2) and 42(2);
    # SSI 2012/319 reg 28(1)). Before April 2022 a claim with Universal Credit
    # counted the Secretary of State's income figure plus the award, including
    # what is deducted from it to pay a third party (SSI 2012/303 reg 26).
    # applicable_income follows the 2021 rules for those claims (#2937), which
    # leave most of the award out. A supplied payment comes before the modelled
    # award.
    with_award = (
        pre_2022
        & ~pensioner
        & benunit("council_tax_reduction_universal_credit_award", period)
    )
    income = applicable_income
    if with_award.any():
        award = where(
            benunit("universal_credit", period) > 0,
            universal_credit_award(benunit, period),
            benunit("council_tax_reduction_working_age_universal_credit_award", period),
        )
        income = where(
            with_award,
            exact_amount(benunit("uc_earned_income_before_work_allowance", period))
            + exact_amount(benunit("uc_unearned_income", period))
            + exact_amount(award),
            income,
        )
    excess_income = max_(0, income - threshold * WEEKS_IN_YEAR)
    # Reg 14(5)(b) withdraws 2 6/7 per cent a day, as reg 13(6)(b) does.
    reduction = max_(0, maximum - excess_income * ctr.means_test.withdrawal_rate)
    return where(scotland, reduction, 0)


def _allocate_childcare(benunit, period, income, rules):
    """Keep the annual reg 78(3) weekly rounding when all care ends in August."""
    person = benunit.members
    months = person(PERIODS, period)
    natural = calendar_periods(person, period)
    early = benunit.any((natural == APRIL_TO_AUGUST) & (months == MONTHS_IN_YEAR))
    if not early.any():
        return income
    other_child = benunit.any(
        (natural == MONTHS_IN_YEAR) & (person("uc_child_index", period) != -1)
    )
    costs = exact_amount(benunit("uc_childcare_element", period)) / (
        rules.childcare.universal_credit_costs_covered
    )
    weeks = WEEKS_IN_YEAR * MONTHS_IN_YEAR / APRIL_TO_AUGUST
    allocated = round_to_penny(costs / weeks, round_down=False) * weeks
    current = exact_amount(
        benunit("council_tax_reduction_working_age_childcare_deduction", period)
    )
    # Leave a capped deduction or a family outside the UC route alone.
    weekly_pence = np.rint(round_to_penny(costs / WEEKS_IN_YEAR, False) * 100)
    uncapped = np.rint(current * 100) == weekly_pence * WEEKS_IN_YEAR
    return where(
        early & ~other_child & uncapped,
        max_(0, income + current - allocated),
        income,
    )


def _scottish_september_award(formula):
    """Keep reg 6 status and reg 57 income together through both means tests."""

    @wraps(formula)
    def calculate(benunit, period, parameters):
        ordinary = formula(benunit, period, parameters)
        rules = parameters(
            period
        ).gov.local_authorities.scotland.council_tax_reduction.working_age
        if not rules.young_person_follows_universal_credit:
            return ordinary
        affected = (
            is_scotland_scheme(benunit.household("country", period))
            & ~benunit("council_tax_reduction_pensioner", period)
            & benunit.any(benunit.members(PERIODS, period) == APRIL_TO_AUGUST)
        )
        if not affected.any():
            return ordinary

        # Annual tax credits cannot be placed in the periods when they
        # were paid. Keep them with the annual child premium.
        affected &= (benunit("child_tax_credit", period) <= 0) & (
            benunit("working_tax_credit", period) <= 0
        )
        if not affected.any():
            return ordinary

        parts = september_parts(
            benunit, period, "simulated_council_tax_reduction_benunit", lambda: ordinary
        )
        if parts is None:
            return ordinary
        return where(affected, weighted_amount(*parts), ordinary)

    return calculate


class simulated_council_tax_reduction_benunit(Variable):
    value_type = float
    entity = BenUnit
    label = "Simulated Council Tax Reduction"
    documentation = (
        "Reductions on a joint bill cannot exceed the tax due (Local Government "
        "Finance Act 1992, section 13A(1)(a)). A Newham working-age claim can "
        "count a student whom a pensioner's claim leaves out. Neither the "
        "regulations nor Newham's scheme says how to share the bill in this "
        "case. The model keeps the pensioner's award and divides any remaining "
        "tax between those working-age claims in proportion to their awards "
        "if the total would exceed the bill. "
        "Both Scottish working-age reductions exclude families whose only "
        "liable applicants are full-time students, subject to exceptions for "
        "children, disability, limited capability for work, Universal Credit "
        "and income-related legacy benefits. For this test the model requires "
        "is_in_full_time_education as well as enrolment. "
        "In Scotland a claim for a home in council tax bands E to H gets the "
        "larger of the ordinary reduction and a separate one, which takes off "
        "the rise in those bands' multipliers on 1 April 2017. The separate "
        "reduction is paid in full up to a weekly income threshold and then "
        "withdrawn at the same rate as the ordinary one. The model reads the "
        "band from council_tax_band, which is band D unless entered. "
        "Before April 2022 the separate reduction for a claim with Universal "
        "Credit counts the income figure for the award plus the award (SSI "
        "2012/303 reg 26). The model has no input for the two amounts that "
        "regulation leaves out: transitional severe disability premium "
        "payments from 26 November 2019, and the £500 payment to NHS and "
        "social care workers from 25 February 2021. "
        "Every scheme works by the week or day. The model multiplies weekly "
        "amounts by 52, so it withdraws 364 days of a reduction from a bill "
        "for 365 or 366, and just above the income where a reduction ends it "
        "can still give a small award. "
        "A reduction under a national scheme that comes to less than half a "
        "penny a year is nil, except beside a reported fallback claim. "
        "The model calculates second adult rebate only for excluded Scottish "
        "students. A liable student can establish 196 days of limited capability "
        "for work through limited_capability_for_work_for_196_days or a full "
        "year of assessed contributory ESA after assessment."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/1992/14/section/13A",
        "https://www.legislation.gov.uk/uksi/2012/2885/schedule/1/paragraph/7",
        "https://www.legislation.gov.uk/ssi/2021/249/regulation/14",
        "https://www.legislation.gov.uk/ssi/2021/249/regulation/20",
        "https://www.legislation.gov.uk/ssi/2012/303/regulation/20/2022-03-31",
        "https://www.legislation.gov.uk/ssi/2021/249/regulation/79",
        "https://www.legislation.gov.uk/ssi/2012/319/regulation/14A",
        "https://www.legislation.gov.uk/ssi/2012/319/regulation/47",
        "https://www.legislation.gov.uk/ssi/2012/303/regulation/14A/2017-04-01",
        "https://www.newham.gov.uk/downloads/file/10753/council-tax-reduction-scheme-2026",
    )

    @_scottish_september_award
    def formula(benunit, period, parameters):
        local_authority_parameters = parameters(period).gov.local_authorities
        england_pensioners_ctr = (
            local_authority_parameters.england.council_tax_reduction.pensioners
        )
        scotland_ctr = local_authority_parameters.scotland.council_tax_reduction
        wales_ctr = local_authority_parameters.wales.council_tax_reduction

        country = benunit.household("country", period)
        # Each claim's scheme follows the applicant's own family (SI 2012/2885
        # reg 3).
        has_pensioner = benunit("council_tax_reduction_pensioner", period)
        england_pensioners = is_england_pensioner_scheme(country, has_pensioner)
        scotland = is_scotland_scheme(country)
        wales = is_wales_scheme(country)
        national_scheme = england_pensioners | scotland | wales

        is_household_head_benunit = benunit(
            "council_tax_reduction_claimant_benunit", period
        )
        would_claim = benunit("would_claim_council_tax_reduction", period)
        bill = benunit.household(
            "council_tax_reduction_maximum_eligible_liability", period
        )
        share = benunit("council_tax_reduction_joint_liability_share", period)
        # The award is worked out in 64 bits, from the pence that the stored
        # 32-bit amounts stand for, so that an award next to half a penny falls
        # on its own side of it.
        liability = exact_amount(bill) * _exact_share(share)
        # Scotland's working-age scheme and the Welsh rules for persons who
        # are not pensioners have their own applicable amounts and income.
        devolved_working_age = benunit(
            "council_tax_reduction_devolved_working_age", period
        )
        applicable_amount = exact_amount(
            where(
                devolved_working_age,
                benunit("council_tax_reduction_working_age_applicable_amount", period),
                benunit("council_tax_reduction_applicable_amount", period),
            )
        )
        applicable_income = exact_amount(
            where(
                devolved_working_age,
                benunit("council_tax_reduction_working_age_applicable_income", period),
                benunit("council_tax_reduction_applicable_income", period),
            )
        )
        if (
            scotland_ctr.working_age.young_person_follows_universal_credit
            and (scotland & ~has_pensioner).any()
        ):
            applicable_income = _allocate_childcare(
                benunit, period, applicable_income, scotland_ctr.working_age
            )
        non_dep_deductions = _exact_deductions(
            benunit("council_tax_reduction_non_dep_deductions", period)
        )

        max_support = select(
            [england_pensioners, scotland, wales],
            [
                england_pensioners_ctr.maximum_support_rate,
                scotland_ctr.maximum_support_rate,
                wales_ctr.maximum_support_rate,
            ],
            default=0.0,
        )
        withdrawal_rate = select(
            [england_pensioners, scotland, wales],
            [
                england_pensioners_ctr.means_test.withdrawal_rate,
                scotland_ctr.means_test.withdrawal_rate,
                wales_ctr.means_test.withdrawal_rate,
            ],
            default=0.0,
        )
        capital_limit = select(
            [england_pensioners, scotland, wales],
            [
                england_pensioners_ctr.means_test.capital_limit,
                scotland_ctr.means_test.capital_limit,
                wales_ctr.means_test.capital_limit,
            ],
            default=0.0,
        )

        excluded, needs_premium, excepted_student = _scottish_student_conditions(
            benunit, period, parameters, scotland & ~has_pensioner
        )
        if needs_premium.any():
            # Schedule 1 para 12 (formerly para 10): the element restores
            # the premium as well as eligibility. Do not add it twice.
            premium = scotland_ctr.working_age.adult_premiums.disability_premium
            weekly = where(
                working_age_couple(benunit, period), premium.couple, premium.single
            )
            applicable_amount = (
                applicable_amount + needs_premium * weekly * WEEKS_IN_YEAR
            )

        excess_income = max_(0, applicable_income - applicable_amount)
        preliminary_award = max_(
            0,
            liability * max_support
            - excess_income * withdrawal_rate
            - non_dep_deductions,
        )
        # A claim gets whichever Scottish reduction is larger (SSI 2021/249
        # regs 13(4) and 14(1)(b); SSI 2012/319 regs 14(3A) and 14A(1)(b)).
        preliminary_award = max_(
            preliminary_award,
            _scottish_bands_e_to_h_reduction(
                benunit,
                period,
                parameters,
                liability,
                applicable_income,
                non_dep_deductions,
            ),
        )
        # An award of less than half a penny is nothing, because other payments
        # ask whether there is an award.
        preliminary_award = where(
            round_to_penny(preliminary_award, round_down=False) > 0,
            preliminary_award,
            0,
        )
        # A paying pensioner claim can cap another family's reported award.
        # Keep the original arithmetic on mixed bills: changing even a
        # fraction of a penny can switch that cap on or off.
        if england_pensioners.any():
            fallback = is_household_head_benunit & ~benunit(
                "council_tax_reduction_scheme_supported", period
            )
            reports = household_total_over_families(
                benunit, benunit("council_tax_benefit_reported", period), fallback
            )
            if (reports > 0).any():
                excess = max_(
                    0,
                    benunit("council_tax_reduction_applicable_income", period)
                    - benunit("council_tax_reduction_applicable_amount", period),
                )
                preliminary_award = where(
                    england_pensioners & (reports > 0),
                    max_(
                        0,
                        bill * share * max_support
                        - excess * withdrawal_rate
                        - benunit("council_tax_reduction_non_dep_deductions", period),
                    ),
                    preliminary_award,
                )
        capital = benunit("council_tax_reduction_assessable_capital", period)
        # Scottish councils count Part 2 capital for the reg 40 limit
        # under reg 41(2) and exclude it from tariff income under
        # reg 31(11)(b). English and Welsh councils exclude it from both
        # under England Sch 1 para 31(2) and Wales Sch 1 para 25(2),
        # following CTB (SPC) reg 34(2), SI 2012/2885 Explanatory
        # Memorandum para 7.5 and DWP HBGM BP1 para P1.210.
        part_2_capital = part_2_capital_total(
            benunit,
            period,
            benunit.members("is_council_tax_reduction_applicant_or_partner", period),
        )
        applicant_family = ~benunit("council_tax_reduction_head_applies_alone", period)
        # On savings credit only, councils use the Secretary of State's
        # capital calculation for the award under HB (SPC) reg 27(6),
        # England Sch 1 para 14(1), Wales Sch 1 para 8(1) and Scotland reg
        # 25(1) and (4). The model takes pension_credit_assessable_capital
        # from a report or infers it. DWP excludes Part 2 capital from
        # deemed income under SPC reg 17(8)(b), the award's only use of
        # capital. The model omits local recalculation during an assessed
        # income period.
        # Recover both amounts' pennies, so that binary noise can't put a total
        # of exactly the limit above it.
        capital = exact_capital(capital) + where(
            scotland
            & has_pensioner
            & ~(applicant_family & pension_credit_supplies_capital(benunit, period)),
            part_2_capital,
            0,
        )
        capital_eligible = exact_total(capital) <= capital_limit
        national_ctr = (
            national_scheme
            * is_household_head_benunit
            * would_claim
            * capital_eligible
            * preliminary_award
        )
        national_ctr = add_suspended_floor_months(
            benunit,
            period,
            parameters,
            national_ctr,
            liability * max_support - non_dep_deductions,
            withdrawal_rate,
            wales,
        )
        # Keep a simulated claim even at zero, so a reported award cannot
        # replace the excluded reduction.
        if excluded.any():
            rate = _student_second_adult_rate(
                benunit, period, parameters, excluded, excepted_student
            )
            rebate = (
                liability
                * rate
                * is_household_head_benunit
                * would_claim
                * capital_eligible
            )
            national_ctr = where(excluded, rebate, national_ctr)
        local_ctr = add(benunit, period, LOCAL_COUNCIL_TAX_REDUCTION_VARIABLES)
        award = national_ctr + local_ctr
        removed = benunit("domestic_rates_support_removed", period)
        award = where(
            removed > 0,
            benunit("council_tax_benefit_reported", period) - removed,
            award,
        )
        newham = is_newham_working_age(
            benunit.household("local_authority", period), country, has_pensioner
        )
        if not (newham & (local_ctr > 0) & (share < 1)).any():
            return award

        # Newham para 29(5) counts students excluded by SI 2012/2885
        # Sch 1 para 7(5). Only claims counting more people have a smaller share.
        person = benunit.members
        pensioner_share = benunit.max(
            person.household.max(benunit.project(share * (national_ctr > 0)))
        )
        limited = newham & (share < pensioner_share)
        other_awards = household_total_over_families(benunit, award, ~limited)
        claims = household_total_over_families(benunit, award, limited)
        # In the pence the bill stands for, as the awards are, so that nothing
        # is left of a bill that they cover.
        remaining = max_(0, exact_total(exact_amount(bill) - other_awards))
        return where(
            limited & (claims > remaining),
            award * remaining / where(claims > 0, claims, 1),
            award,
        )
