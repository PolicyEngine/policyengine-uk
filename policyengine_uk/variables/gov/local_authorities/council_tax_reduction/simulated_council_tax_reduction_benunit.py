from policyengine_uk.model_api import *
from policyengine_uk.utils.capital_valuation import exact_amount, exact_total
from policyengine_uk.utils.part_2_capital import (
    part_2_capital_total,
    pension_credit_supplies_capital,
)
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.config import (
    is_england_pensioner_scheme,
    is_newham_working_age,
    is_scotland_scheme,
    is_wales_scheme,
)
from policyengine_uk.variables.gov.dwp.pension_credit.pension_credit_earnings_income_tax import (
    person_variable_with_inputs,
)
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.working_age._applicant import (
    working_age_applicant_or_partner,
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


LOAN = "student_loan_counted_for_benefits"
GRANT = "student_grant_counted_for_benefits"
PERIODS = "uc_student_income_assessment_periods"


def average_over_periods(benunit, period, parameters, places, reduction):
    """The year's reduction where student income counts in some assessment
    periods only: the average of the reductions that each period's
    circumstances would give for a year."""
    person = benunit.members
    amount = {
        name: np.round(max_(0, person(name, period).astype(np.float64)), 2)
        for name in (LOAN, GRANT)
    }
    periods = np.clip(person(PERIODS, period), 0, MONTHS_IN_YEAR)
    changes = (
        working_age_applicant_or_partner(person, period)
        & benunit.project(
            places & benunit("council_tax_reduction_claimant_benunit", period)
        )
        & (periods > 0)
        & ((amount[LOAN] > 0) | (amount[GRANT] > 0))
    )
    varies = benunit.any(changes & (periods < MONTHS_IN_YEAR))
    if not varies.any():
        return reduction
    changes = changes & benunit.project(varies)
    scale = MONTHS_IN_YEAR / max_(periods, 1)
    disregards = parameters(
        period
    ).gov.local_authorities.council_tax_reduction.income_disregards.student_income
    costs = where(
        is_scotland_scheme(person.household("country", period)) & (period.start.year >= 2022),
        0,
        disregards.travel_costs + disregards.books_and_equipment,
    )
    income = person("uc_student_income", period).astype(np.float64)

    def year_of(value, counts, cost):
        whole = where(value > cost, (value - cost) * scale + cost, value)
        return where(changes, where(counts, whole, 0), value)

    total = 0
    starts = [0, *sorted({int(n) for n in periods[changes] if n < MONTHS_IN_YEAR})]
    for start, end in zip(starts, [*starts[1:], MONTHS_IN_YEAR]):
        counts = periods > start
        inputs = {
            LOAN: year_of(amount[LOAN], counts, costs),
            GRANT: year_of(amount[GRANT], counts, where(amount[LOAN] > 0, 0, costs)),
            "uc_student_income": year_of(income, counts, 0),
            PERIODS: where(changes, MONTHS_IN_YEAR, periods),
        }
        total += (end - start) * person_variable_with_inputs(
            benunit.simulation,
            period,
            inputs,
            lambda people, period: people.simulation.populations["benunit"](
                "simulated_council_tax_reduction_benunit", period
            ),
        )
    return where(varies, total / MONTHS_IN_YEAR, reduction)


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
        "if the total would exceed the bill."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/1992/14/section/13A",
        "https://www.legislation.gov.uk/uksi/2012/2885/schedule/1/paragraph/7",
        "https://www.newham.gov.uk/downloads/file/10753/council-tax-reduction-scheme-2026",
    )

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
        liability = bill * share
        # Scotland's working-age scheme and the Welsh rules for persons who
        # are not pensioners have their own applicable amounts and income.
        devolved_working_age = benunit(
            "council_tax_reduction_devolved_working_age", period
        )
        applicable_amount = where(
            devolved_working_age,
            benunit("council_tax_reduction_working_age_applicable_amount", period),
            benunit("council_tax_reduction_applicable_amount", period),
        )
        applicable_income = where(
            devolved_working_age,
            benunit("council_tax_reduction_working_age_applicable_income", period),
            benunit("council_tax_reduction_applicable_income", period),
        )
        non_dep_deductions = benunit("council_tax_reduction_non_dep_deductions", period)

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

        excess_income = max_(0, applicable_income - applicable_amount)
        preliminary_award = max_(
            0,
            liability * max_support
            - excess_income * withdrawal_rate
            - non_dep_deductions,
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
        capital = exact_amount(capital) + where(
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
        local_ctr = add(benunit, period, LOCAL_COUNCIL_TAX_REDUCTION_VARIABLES)
        award = average_over_periods(
            benunit,
            period,
            parameters,
            scotland
            | wales
            | (
                add(
                    benunit,
                    period,
                    [v for v in LOCAL_COUNCIL_TAX_REDUCTION_VARIABLES if "oxford" not in v],
                )
                >= 0
            )
            & np.isin(
                benunit.household("local_authority", period).decode_to_str(),
                ["MERTON", "NEWHAM", "KINGSTON_UPON_THAMES", "WESTMINSTER"],
            ),
            national_ctr + local_ctr,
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
        remaining = max_(0, bill - other_awards)
        return where(
            limited & (claims > remaining),
            award * remaining / where(claims > 0, claims, 1),
            award,
        )
