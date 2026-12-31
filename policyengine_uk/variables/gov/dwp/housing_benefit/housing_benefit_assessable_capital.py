from policyengine_uk.model_api import *
from policyengine_uk.utils.capital_valuation import (
    exact_amount,
    round_to_penny,
    household_capital_amounts,
    valued_household_sources,
    valued_person_capital,
)
from policyengine_uk.utils.supplied_inputs import latest_supplied_input_period
from policyengine_uk.variables.gov.dwp._person_capital_pool import (
    counted_person_sources,
)


def family_capital(benunit, period, parameters, p):
    """Keep the original order of operations in homes without a financial report."""
    household = benunit.household
    group = household.reference_entity
    amounts = household_capital_amounts(group, period, parameters, p)
    adults = benunit.members("is_claimant_or_partner", period)
    own_isas = valued_person_capital(benunit, period, parameters, p, adults)
    count = benunit.sum(adults)
    total = household.transform_and_bubble_up(group.sum(adults))
    report = exact_amount(benunit("benunit_reported_capital", period))
    financial = {k: v for k, v in amounts.items() if k not in p.property_sources}
    if not financial and not counted_person_sources(p, parameters(period)):
        report = np.full_like(report, -1)

    def value(sources):
        return household.transform_and_bubble_up(
            valued_household_sources(group, period, p, sources)
        )

    ordinary = where(total > 0, value(amounts) * count / max_(1, total), 0) + own_isas
    recorded = report >= 0
    if not recorded.any():
        return ordinary
    # The latest report that the year's value can come from: one that starts by
    # its first day.
    entered = latest_supplied_input_period(
        benunit, "benunit_reported_capital", period.offset(1, "day")
    )
    if entered is not None and entered.start < period.start:
        # A report divides the savings of the year it was entered for. Carried
        # forward, it holds for its own family only, in a home without property.
        has_property = np.zeros_like(recorded)
        for source in amounts:
            if source in p.property_sources:
                has_property |= household(source, period) > 0
        return where(recorded & ~has_property, report, ordinary)

    # Count each report once, even when the head input is absent or incomplete.
    covered = benunit.project(recorded)
    first = benunit.members_position == 0
    deduction = benunit.project(max_(0, report - own_isas))
    claimed = household.transform_and_bubble_up(group.sum(where(first, deduction, 0)))
    remaining = max_(0, value(financial) - claimed)
    missing = household.transform_and_bubble_up(group.sum(adults & ~covered))
    savings = where(recorded, report, own_isas + remaining * count / max_(1, missing))
    property_value = value(
        {k: v for k, v in amounts.items() if k in p.property_sources}
    )
    shared = savings + property_value * count / max_(1, total)
    return where(
        household.transform_and_bubble_up(group.any(covered)), shared, ordinary
    )


class housing_benefit_assessable_capital(Variable):
    value_type = float
    entity = BenUnit
    label = "Housing Benefit assessable capital"
    documentation = (
        "Housing Benefit capital counted from the configured capital sources. "
        "The formula values each household source, less the ISA balances it "
        "counts in their holders' own benunits, at market value less 10% where a sale would incur "
        "expenses and less any debt secured on it (reg. 47 of SI 2006/213, "
        "reg. 45 of SI 2006/214), and values each "
        "such ISA balance as it values that household source. "
        "The "
        "formula counts person-level sources, such as a Lifetime ISA and the cash and "
        "stocks and shares ISAs, only in the holder's own benunit and only for its "
        "claimant or partner (is_claimant_or_partner), and excludes dependants' "
        "capital. It subtracts the ISA balances from the household capital before "
        "allocating the remainder. The formula allocates the unidentified household "
        "remainder by claimant and partner counts; children and young persons add no "
        "weight. A nonnegative benunit_reported_capital includes the family's "
        "own ISAs. Only its excess over them reduces the savings shared among "
        "families without reports. Reports don't count when no financial "
        "source does. All families share net property by claimant and partner counts. "
        "This needs reports entered for the year itself. A report carried "
        "forward from an earlier year counts for its own family only, in a home "
        "without land or property. "
        "A nonnegative housing_benefit_reported_capital replaces this family's "
        "whole assessment without changing other families' shares. "
        "For savings credit alone, it uses the Pension Credit capital "
        "assessment. For a family on Universal Credit, Income Support, income-based "
        "Jobseeker's Allowance or income-related Employment and Support Allowance "
        "(housing_benefit_on_passporting_benefit), and for a pension-age family "
        "receiving a guarantee credit (the guarantee credit passport), it returns "
        "zero."
    )
    definition_period = YEAR
    unit = GBP
    quantity_type = STOCK
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/25",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/44",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/23",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/44",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/22",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/41",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/21",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/42",
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/6/paragraph/5",
        "https://www.legislation.gov.uk/nisr/2006/405/schedule/7/paragraph/5",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/2",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/26",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/27",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/24",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/25",
    )

    def formula(benunit, period, parameters):
        pension_age_regulations = benunit(
            "housing_benefit_pension_age_regulations_apply", period
        )
        p = parameters(period).gov.dwp.housing_benefit.means_test.capital
        own_capital = family_capital(benunit, period, parameters, p)
        complete = exact_amount(benunit("housing_benefit_reported_capital", period))
        own_capital = where(complete >= 0, complete, own_capital)
        # SI 2006/214 reg 27(6) (NI: SR 2006/406 reg 25(6)): where the award of
        # Pension Credit is savings credit only, the Secretary of State's
        # calculation of capital is used, and the £16,000 limit applies to it.
        # The recalculation when capital rises above £16,000 during an
        # assessed income period (reg 27(7) and (8)) is not modelled. That
        # regulation is in the pension-age regulations, so it applies only
        # where they do.
        savings_credit_only = pension_age_regulations & benunit(
            "in_receipt_of_savings_credit_only", period
        )
        capital = where(
            savings_credit_only,
            exact_amount(benunit("pension_credit_assessable_capital", period)),
            own_capital,
        )
        # Guarantee Credit passport: SI 2006/214 reg 26 (NI: SR 2006/406
        # reg 24) disregards the whole of the capital and income of a
        # claimant in receipt, or whose partner is in receipt, of a
        # guarantee credit. By reg 2(5), receipt includes awards withheld
        # solely under SPC Regs 2002 reg 13 (small amounts), which the
        # model does not withhold. Entitlement without a claim is not receipt.
        passported = pension_age_regulations & benunit(
            "in_receipt_of_guarantee_credit", period
        )
        # SI 2006/213 Sch 6 para 5 (NI: SR 2006/405 Sch 7 para 5) disregards
        # "the whole of his capital" where a claimant is on universal credit,
        # income support, an income-based jobseeker's allowance or an
        # income-related employment and support allowance (para 6: a
        # joint-claim partner on income-based JSA). With no capital the tariff
        # income is nil and the capital limit is met. See
        # housing_benefit_applicable_income for the age and benefit cap points.
        on_passporting_benefit = benunit(
            "housing_benefit_on_passporting_benefit", period
        )
        # The model rounds its own assessment to the nearest penny where HB permits it.
        # See reg. 80 and pension-age reg. 61(7) as made, renumbered to reg. 61(6)
        # when the substitution in SI 2007/2869 applies.
        return round_to_penny(
            where(passported | on_passporting_benefit, 0, max_(0, capital)),
            p.round_down,
        )
