from policyengine_uk.model_api import *
from policyengine_uk.utils.assessed_esa_award import assessed_award_weeks
from policyengine_uk.utils.carried_interest import assessed_without_carried_interest
from policyengine_uk.utils.single_precision import (
    exact_amount,
    exact_pence,
    exact_weekly_pence,
)
from policyengine_uk.utils.social_rent import rent_after_size_criteria
from policyengine_uk.utils.state_pension import explicitly_false_rows
from policyengine_uk.utils.supplied_inputs import stored_as_input, supplied_rows
from policyengine_uk.variables.gov.dwp.housing_benefit._esa_components import (
    component_weeks,
    has_disability_premium,
    support_component_weeks,
    support_group_adjustment,
)
from policyengine_uk.variables.gov.dwp.housing_benefit.applicable_income.housing_benefit_applicable_income import (
    hb_income_before_deductions,
    housing_benefit_applicable_income,
)
from policyengine_uk.variables.gov.dwp.housing_benefit.applicable_income.housing_benefit_applicable_income_disregard import (
    hb_segment_deductions,
)
from policyengine_uk.variables.gov.dwp.housing_benefit.applicable_income.housing_benefit_applied_standard_earnings_disregard import (
    has_work_not_found_exempt,
)
from policyengine_uk.variables.gov.dwp.housing_benefit.applicable_income.housing_benefit_specified_or_temporary_accommodation_disregard import (
    hb_accommodation_segments,
    hb_apply_defined_for,
    hb_uses_annual_override,
)
from policyengine_uk.variables.gov.dwp.housing_benefit.housing_benefit_claimant_has_limited_capability_for_work import (
    claimant_assessed,
    entered_uc_decision,
    hb_claimant_limited_capability,
)
from policyengine_uk.variables.gov.dwp.housing_benefit.housing_benefit_eligible_rent import (
    eligible_rent_pence,
)


def _esa_claim(benunit, period, decision):
    """Sch 3 para 21. A decision alone establishes no ESA claim."""
    person = benunit.members
    claimant = person("is_claimant_or_partner", period)
    award = claimant & person("has_own_esa_award", period)
    past = person("had_main_phase_esa_claim", period)
    credits = claimant & person("receives_limited_capability_for_work_credits", period)
    past_claim = benunit.any(claimant & past & ~credits)
    if (past_claim & decision).any():
        closed = (
            decision
            & ~benunit.any(award)
            & ~benunit("housing_benefit_has_main_phase_esa", period)
        )
        answered = supplied_rows(
            person, "receives_limited_capability_for_work_credits", period
        )
        past_claim = benunit.any(
            claimant & past & ~credits & ~(benunit.project(closed) & answered)
        )
    # Either adult may have the credits beside the other one's claim.
    past_claim |= benunit.any(claimant & past) & benunit.any(credits)
    limited = benunit(
        "housing_benefit_claimant_has_limited_capability_for_work", period
    )
    esa = benunit.any(award) | (limited & (~decision | past_claim))
    return esa, past_claim


def _applicable_amount_too_low(benunit, period, parameters, decision, esa, past_claim):
    """Whether the applicable amount may leave out something the law gives this
    family (SI 2006/213 Sch 3): the children's amounts (para 2, #2825), an ESA
    component that the amount doesn't hold already (paras 23 and 24), the full
    allowance for a single claimant under 25 on main-phase ESA (paras 1(1)(a)
    and 1A), or the disability premium for an award or blindness entered
    without the disability indicator (para 13), where an entry rules it out."""
    name = "housing_benefit_applicable_amount"
    if stored_as_input(benunit, name, period):
        # An entered amount is complete. The engine stores 0 for the families
        # it wasn't entered for (#3350), and the law never gives 0.
        return benunit(name, period) == 0
    person = benunit.members
    claimant = person("is_claimant_or_partner", period)
    # An award from before 3 April 2017 keeps the work-related activity
    # component (para 23), and the model can't tell it from a later one.
    limited_capability = benunit(
        "housing_benefit_claimant_has_limited_capability_for_work", period
    )
    award = claimant & person("has_own_esa_award", period)
    past = person("had_main_phase_esa_claim", period)
    credits = claimant & person("receives_limited_capability_for_work_credits", period)
    # Entering housing_benefit_has_main_phase_esa gives the full allowance.
    lower_allowance = (
        (benunit("eldest_claimant_or_partner_age", period) < 25)
        & benunit("is_housing_benefit_single_claimant", period)
        & ~benunit("housing_benefit_has_main_phase_esa", period)
    )
    if period.start.year >= 2015 and decision.any():
        # The applicable amount has the full allowance with the component.
        support, work = component_weeks(benunit, period)
        main_phase = support_component_weeks(benunit, period, support, work) > 0
        if period.start.year < 2017:
            main_phase |= benunit.any(work > 0)
        lower_allowance = lower_allowance & ~(decision & main_phase)
    if period.start.year >= 2017 and esa.any():
        # Sch 3 para 21(2), SI 2017/204. Assume that a claim shown by credits
        # alone, or by contributory ESA within the main rate and so without a
        # component, began on or after 3 April 2017. Either adult may still
        # be missing the support component (para 24).
        credited = claimant & person(
            "receives_limited_capability_for_work_credits", period
        )
        country = benunit.household("country", period)
        own_award = person("has_own_esa_award", period) | (
            add(person, period, ["incapacity_benefit", "sda"]) > 0
        )
        esa_rates = parameters(period).gov.dwp.ESA.contrib
        reported = person("esa_contrib_reported", period)
        # A private pension above £85 a week can bring an award that holds a
        # component below the main rate.
        without_component = (
            claimant
            & (reported > 0)
            & (reported <= esa_rates.main_rate * WEEKS_IN_YEAR + 0.005)
            & (
                person("private_pension_income", period)
                <= esa_rates.pension_disregard * WEEKS_IN_YEAR
            )
            & (person("esa_income_reported", period) <= 0)
            & (add(person, period, ["incapacity_benefit", "sda"]) <= 0)
            & ~person("esa_includes_support_component", period)
        )
        recent_claim = (
            benunit.any(credited | without_component)
            & ~benunit.any(claimant & own_award & ~without_component)
            & (
                benunit.any(without_component)
                | ~benunit("housing_benefit_has_main_phase_esa", period)
            )
            & (country != country.possible_values.NORTHERN_IRELAND)
            & ~benunit("housing_benefit_pension_age_regulations_apply", period)
        )
        possible_support = benunit.any(
            claimant & person("uc_limited_capability_for_WRA", period)
        )
        esa = esa & (~recent_claim | possible_support | lower_allowance)
    # No component goes with the disability premium (para 22(1)). Where para
    # 13(9) rules out the premium that the model gives, it is still larger than
    # the component, but smaller than the component and the full allowance.
    has_premium = benunit("disability_premium", period) > 0
    counted = np.zeros(benunit.count, dtype=bool)
    component_in_amount = np.zeros(benunit.count, dtype=bool)
    supported = claimant & person("esa_includes_support_component", period)
    if period.start.year >= 2015:
        # The applicable amount includes the components still payable and
        # the full allowance for work-group weeks (Sch 3 para 1A).
        support, work = component_weeks(benunit, period)
        contrib = parameters(period).gov.dwp.ESA.contrib
        complete = (contrib.work_related_activity_component > 0) | lower_allowance
        if period.start.year >= 2017 and (work > 0).any():
            # Main-phase confirmation alone can describe a protected award.
            # Accepted work-group weeks establish the plain allowance at any
            # age. Keep the safeguard for a partner's separate report, and for a
            # partner found to have limited capability for work-related activity
            # without an award: the enhanced disability premium (para 15(1)(a))
            # or the support component (para 21) may be missing.
            _, assessed_work, _ = assessed_award_weeks(person, period)
            other = (assessed_work == 0) & (
                award | (claimant & person("uc_limited_capability_for_WRA", period))
            )
            complete = complete | (
                benunit.any(claimant & (assessed_work > 0)) & ~benunit.any(other)
            )
        counted = benunit.any(support > 0) | (benunit.any(work > 0) & complete)
        counted |= support_component_weeks(benunit, period, support, work) > 0
        if decision.any():
            _, included = support_group_adjustment(
                benunit, period, parameters, support, work
            )
            work_in_amount = (
                (period.start.year < 2017)
                & benunit.any(work > 0)
                & ~has_disability_premium(benunit, period)
            )
            component_in_amount = (
                decision
                & ((included > 0) | work_in_amount)
                & ~benunit("housing_benefit_pension_age_regulations_apply", period)
            )
        supported = supported & (support == 0)
    too_low = esa & ~counted & (~has_premium | lower_allowance)
    # The support component (para 24) brings the enhanced disability premium
    # (para 15), and together they are larger than the disability premium.
    too_low = too_low | benunit.any(
        person("is_child_or_young_person_for_housing_benefit", period) | supported
    )
    awards = [
        "pip",
        "dla",
        "armed_forces_independence_payment",
        "sda_pre_overlap",
        "incapacity_benefit",
    ]
    qualifies = (add(person, period, awards) > 0) | person("is_blind", period)
    credited_rows = credits
    # Credits may conceal a past claim unless that person ruled one out.
    if (benunit.any(credits & ~past) & decision).any():
        credits = credits & ~(
            benunit.project(decision)
            & supplied_rows(person, "had_main_phase_esa_claim", period)
        )
    # Nothing is missing once the component is in the applicable amount, except
    # the full allowance for a claimant under 25 (para 1A).
    component_possible = (benunit.any(credits) | past_claim) & (
        ~counted | lower_allowance
    )
    assessed = hb_claimant_limited_capability(benunit, period)
    if decision.any():
        # A partner's credits for limited capability for work rule the premium
        # out too, as in the disability premium itself. Credits for incapacity,
        # beside Incapacity Benefit or Severe Disablement Allowance, don't.
        name = "housing_benefit_claimant_has_limited_capability_for_work"
        incapacity = add(person, period, ["incapacity_benefit", "sda_pre_overlap"]) > 0
        known = (
            award | entered_uc_decision(person, period) | (credited_rows & ~incapacity)
        )
        assessed |= (
            decision
            & claimant_assessed(benunit, period, known)
            & ~explicitly_false_rows(benunit, name, period)
        )
    ruled_out = limited_capability | (assessed & ~component_possible)
    # Para 22(1) precludes an ordinary premium beside the component, even
    # where the other partner has credits but no decision. Keep the existing
    # checks for a lower personal allowance rather than presuming it is missing.
    return where(
        component_in_amount & ~lower_allowance,
        benunit.any(person("is_child_or_young_person_for_housing_benefit", period)),
        too_low | (benunit.any(claimant & qualifies) & ~has_premium & ~ruled_out),
    )


def _permitted_work_was_calculated(benunit, period):
    """Whether the calculated permitted-work amount (Sch 4 para 10A) replaces
    the other disregards (para 10A(2))."""
    return (benunit("housing_benefit_permitted_work_disregard", period) == 0) & (
        benunit("housing_benefit_applied_standard_earnings_disregard", period)
        > benunit("housing_benefit_special_earnings_disregard", period)
    )


def _earnings_disregard_too_low(benunit, period, parameters, decision, esa):
    """Whether a claimant or partner has pay with a larger disregard (SI
    2006/213 Sch 4) that hasn't been entered. Two answers: £20 a week for a
    carer's pay (para 5) or for either partner's beside ESA (para 3(2)), and the
    permitted-work amount (para 10A) for someone's own pay beside ESA,
    Incapacity Benefit, Severe Disablement Allowance or credits for limited
    capability for work."""
    person = benunit.members
    claimant = person("is_claimant_or_partner", period)
    pay = add(person, period, ["employment_income", "self_employment_income"])
    earner = claimant & (pay > 0)
    award = person("has_own_esa_award", period) | (
        add(person, period, ["incapacity_benefit", "sda"]) > 0
    )
    carer = person("is_entitled_to_carer_benefit", period)
    works = benunit.any(earner)
    has_award = benunit.any(claimant & award) | esa
    # Neither £20 applies to a lone parent, who has £25 (para 4).
    twenty_pounds = (
        (benunit.any(earner & carer) | (works & has_award))
        & ~benunit("is_housing_benefit_lone_parent", period)
        & ~benunit("housing_benefit_special_earnings_disregard_eligible", period)
    )
    # The limited capability input doesn't say which partner has it, so it
    # counts here for a single claimant only.
    single = benunit("is_housing_benefit_single_claimant", period)
    # With a decision and continuing credits the permitted-work calculation
    # already tests this single worker. The family answer adds no evidence.
    checked = decision & benunit.any(
        earner & person("receives_limited_capability_for_work_credits", period)
    )
    qualifying_earner = benunit.any(earner & award) | (works & single & esa & ~checked)
    # It adds nothing where the other disregard takes all the pay off.
    permitted_work = qualifying_earner & (
        benunit("housing_benefit_net_earnings", period)
        > benunit("housing_benefit_special_earnings_disregard", period)
    )
    # The permitted-work amount replaces the others (para 10A(2)). An income
    # entered for the family already takes its disregards off.
    # The calculation already checks each worker's credits, including
    # partners the family-level limited capability flag cannot identify.
    # It may still miss exempt pay of the other partner.
    replaced = works & _permitted_work_was_calculated(benunit, period)
    if replaced.any():
        replaced &= ~has_work_not_found_exempt(benunit, period, parameters)
    unsettled = (
        ~replaced
        & (benunit("housing_benefit_permitted_work_disregard", period) == 0)
        & (not stored_as_input(benunit, "housing_benefit_applicable_income", period))
    )
    return twenty_pounds & unsettled, permitted_work & unsettled


def _missing_from_twenty_pounds(benunit, period, parameters):
    """The pence of pay that £20 a week (Sch 4 paras 3(2) and 5) would take off
    beyond the disregard applied."""
    p = parameters(period).gov.dwp.housing_benefit.means_test.income_disregard
    pay = exact_amount(benunit("housing_benefit_net_earnings", period))
    applied = exact_amount(
        benunit("housing_benefit_applied_standard_earnings_disregard", period)
    )
    return 100 * max_(0, min_(p.special * WEEKS_IN_YEAR, pay) - applied)


def _payable_award(pence, minimum):
    """The annual award, or nothing where the weekly award, to the nearest
    penny, is below the minimum (regs 75 and 80(8))."""
    # Rounding to a millionth of a penny removes only 64-bit noise.
    weekly = np.floor(np.round(pence, 6) / WEEKS_IN_YEAR + 0.5) / 100
    return where(weekly < minimum, 0, max_(0, pence / 100))


class housing_benefit_entitlement(Variable):
    label = "Housing Benefit entitlement"
    documentation = (
        "The appropriate maximum Housing Benefit (the eligible rent less "
        "non-dependant deductions), with social rent reduced for spare "
        "bedrooms before deductions, less 65% of the excess of applicable "
        "income over the applicable amount. Social rent stays unreduced for a "
        "family above its applicable amount where the model may leave out part "
        "of that amount (children's amounts, an ESA component, the full "
        "allowance on main-phase ESA under 25 or a disability premium), or "
        "an earnings disregard for caring, incapacity or limited capability "
        "for work. A larger applied disregard resolves the earnings shortfall "
        "for either partner or a single claimant. From 2017–18, assume "
        "working-age GB claims shown by credits alone, or by contributory "
        "ESA within its main rate, began on or after 3 April 2017 "
        "and need no work-related activity component. Retain the safeguard "
        "where a support component may be missing or the claimant is under "
        "25. Entered weeks in the work-related group establish the full "
        "allowance at any age. With a calculated permitted-work amount or "
        "an entered Universal Credit limited capability decision for the "
        "claimant or partner, the award never "
        "exceeds the reduced rent less non-dependant deductions. Where the Local "
        "Housing Allowance applies, the eligible rent is the maximum rent "
        "(LHA), which is the "
        "lower of the LHA rate and the rent, so the cap applies before the "
        "taper. When accommodation earnings disregards change within the "
        "fiscal year, calculate income floors, the Working Tax Credit "
        "disregard, childcare/earnings limits, the income threshold, taper "
        "and payment minimum separately in each segment, then combine "
        "completed awards. Pay nothing where the weekly award, to the "
        "nearest penny (half up), is below the 50p minimum, and the unrounded "
        "award otherwise. The regulations let a council round fractions of a "
        "penny where appropriate (reg 80(8)), and this assumes it does so "
        "before it tests the minimum. The model stores amounts as 32-bit "
        "numbers, so work the award out from the pence they stand for: whole "
        "pence, weekly amounts in whole pence, and a share of a whole-penny "
        "rent. An income after tax that isn't in whole pence counts as "
        "stored. Annual earnings, rent, "
        "ages and household status remain constant. Other parameters keep "
        "the model's annual convention. Supplied annual income/deductions "
        "and replacement formulas retain their normal override semantics. "
        "Apply in each segment any defined_for condition a reform author "
        "adds to applicable income, a disregard, the childcare deduction or "
        "its limit. "
        "Annual income intermediates are not period-specific assessments."
    )
    entity = BenUnit
    definition_period = YEAR
    value_type = float
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/A13",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/B13",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/12BA",
        "https://www.legislation.gov.uk/ukpga/1992/4/section/130",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/12D",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/13D",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/70",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/71",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/75",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/80",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/12D",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/13D",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/50",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/51",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/56",
        "https://www.legislation.gov.uk/ukpga/1992/7/section/129",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/13C",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/14D",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/68",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/69",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/73",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/13C",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/14D",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/48",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/49",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/54",
        "https://www.legislation.gov.uk/uksi/2026/753/regulation/1",
        "https://www.legislation.gov.uk/uksi/2026/978/regulation/2",
        "https://www.legislation.gov.uk/nisr/2026/157/regulation/2",
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/5/paragraph/56",
    )

    def formula(benunit, period, parameters):
        without = assessed_without_carried_interest(
            benunit, period, "housing_benefit_entitlement"
        )
        if without is not None:
            return without
        # Where a maximum rent (LHA) is determined, it is the eligible rent
        # (SI 2006/213 and SI 2006/214 reg 12D(2)(a); NI SR 2006/405 and
        # SR 2006/406 reg 13C(2)(a)). LHA_cap is the LHA rate or, where the
        # rent is lower, the rent (the cap rent: reg 13D(5); NI reg 14D(5)),
        # or the rent less meals after a rent officer's board and attendance
        # finding (reg 13C(5)(e), 13(7)). Otherwise charges for meals are not
        # eligible (reg 12B(2)(b) and Sch 1 paras 1(a)(i) and 2).
        # Work in the pence that the stored 32-bit amounts stand for, so that
        # storage can't move an award across the minimum.
        rent = eligible_rent_pence(benunit, period)
        meals = exact_weekly_pence(benunit("housing_benefit_meals_deduction", period))
        rent_less_meals = max_(0, rent - meals)
        lha_rate = exact_weekly_pence(benunit("housing_benefit_LHA_rate", period))
        lha_cap = exact_pence(
            benunit("LHA_cap", period),
            where(
                benunit("housing_benefit_board_and_attendance_determination", period),
                rent_less_meals,
                min_(rent, lha_rate),
            ),
        )
        social = benunit.any(benunit.members("in_social_housing", period))
        non_lha_rent = rent_after_size_criteria(
            benunit, period, parameters, rent_less_meals, social, uc=False
        )
        lha_eligible = benunit("LHA_eligible", period)
        eligible_rent = where(lha_eligible, lha_cap, non_lha_rent)
        rent_before_reduction = where(
            lha_eligible, lha_cap, max_(non_lha_rent, rent_less_meals)
        )
        # The appropriate maximum Housing Benefit is the eligible rent less
        # non-dependant deductions (SI 2006/213 reg 70, SI 2006/214 reg 50;
        # NI regs 68 and 48).
        deductions = exact_weekly_pence(
            benunit("housing_benefit_non_dep_deductions", period)
        )
        # Where the applicable amount or an earnings disregard is too low, the
        # taper already takes too much, and the spare bedroom reduction would
        # usually take the award further from the law. Keep the whole rent
        # above the applicable amount there until the children's amounts
        # (#2825) are added and the model works out the under-25 allowance and
        # the disregards.
        person = benunit.members
        decision = benunit.any(
            person("is_claimant_or_partner", period)
            & entered_uc_decision(person, period)
        )
        esa, past_claim = _esa_claim(benunit, period, decision)
        amount_too_low = _applicable_amount_too_low(
            benunit, period, parameters, decision, esa, past_claim
        )
        twenty_pounds, permitted_work = _earnings_disregard_too_low(
            benunit, period, parameters, decision, esa
        )
        keeps_whole_rent = amount_too_low | twenty_pounds | permitted_work
        # Beside a decision, where nothing but the £20 is missing, count just
        # the part of it that the applied disregard leaves out.
        only_twenty = decision & twenty_pounds & ~amount_too_low & ~permitted_work
        missing = np.zeros(benunit.count)
        if only_twenty.any():
            missing = _missing_from_twenty_pounds(benunit, period, parameters)
        # The law never pays more than the reduced rent less deductions. The
        # whole rent makes up for a disregard that is too low, and a
        # calculated permitted-work amount no longer is.
        capped = _permitted_work_was_calculated(benunit, period) | decision
        # 65% of the excess of income over the applicable amount is deducted
        # from the maximum (SSCBA 1992 s.130(3)(b), SI 2006/213 reg 71,
        # SI 2006/214 reg 51; NI: SSCB(NI)A 1992 s.129(3)(b), regs 69(b) and
        # 49(b)).
        applicable_amount = exact_weekly_pence(
            benunit("housing_benefit_applicable_amount", period)
        )
        income = exact_pence(benunit("housing_benefit_applicable_income", period))
        hb = parameters(period).gov.dwp.housing_benefit

        def payable_award(assessed_income):
            excess = max_(0, assessed_income - applicable_amount)
            # Rounding to a millionth of a penny removes only 64-bit noise.
            tapered = np.round(excess, 6) > 0
            rent = where(
                keeps_whole_rent & tapered, rent_before_reduction, eligible_rent
            )
            rate = hb.means_test.withdrawal_rate
            award = rent - deductions - excess * rate
            reduced = eligible_rent - deductions - (excess - missing) * rate
            award = where(only_twenty, min_(award, reduced), award)
            award = where(capped, min_(award, eligible_rent - deductions), award)
            return _payable_award(award, hb.minimum_weekly_amount)

        segments = list(hb_accommodation_segments(benunit, period, parameters))
        if len(segments) == 1 or hb_uses_annual_override(
            benunit,
            period,
            "housing_benefit_applicable_income",
            housing_benefit_applicable_income.formula,
        ):
            return payable_award(income)
        income_before_deductions = hb_income_before_deductions(
            benunit, period, parameters
        )
        retain_annual_income = benunit(
            "housing_benefit_pension_age_regulations_apply", period
        ) | benunit("housing_benefit_on_passporting_benefit", period)
        annual_award = benunit.empty_array()
        for accommodation, share in segments:
            disregard, wtc_disregard, childcare = hb_segment_deductions(
                benunit, period, parameters, accommodation
            )
            # Reg 40(2), Sch 5 para 56: each segment's own WTC disregard,
            # as for the annual income.
            segment_income = where(
                retain_annual_income,
                income,
                # In pounds, as a reform's default income is, then in pence.
                100
                * hb_apply_defined_for(
                    benunit,
                    period,
                    "housing_benefit_applicable_income",
                    max_(
                        0,
                        income_before_deductions
                        - exact_amount(disregard)
                        - exact_amount(wtc_disregard)
                        - exact_amount(childcare),
                    ),
                ),
            )
            annual_award = annual_award + share * payable_award(segment_income)
        return annual_award
