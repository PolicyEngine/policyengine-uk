from policyengine_uk.model_api import *
from policyengine_uk.utils.capital_valuation import (
    exact_amount,
    household_capital_amounts,
    round_to_penny,
    valued_household_sources,
    valued_person_capital,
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
        "weight. A nonnegative benunit_reported_capital, including zero, replaces "
        "the family's share of the savings and investments and its person-level "
        "sources. The formula subtracts it, less the family's own Lifetime ISA, "
        "from the household's savings and investments, which never include a "
        "Lifetime ISA, and allocates what is left among the families without a "
        "record. The record leaves out land and property "
        "(property_sources), which the formula allocates among all the "
        "household's claimants and partners either way. "
        "A nonnegative housing_benefit_reported_capital replaces this family's "
        "whole assessment without reallocating either pool. "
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
        person = benunit.members
        pension_age_regulations = benunit(
            "housing_benefit_pension_age_regulations_apply", period
        )
        p = parameters(period).gov.dwp.housing_benefit.means_test.capital
        household = benunit.household
        group = household.reference_entity
        claimant_or_partner = person("is_claimant_or_partner", period)
        # A family's own record covers its claimant's and partner's ISAs, so
        # leave their cash and stocks and shares ISAs in the pool and subtract
        # the record. Subtract every other person's ISA here.
        reported_capital = exact_amount(benunit("benunit_reported_capital", period))
        has_report = reported_capital >= 0
        covered = claimant_or_partner & benunit.project(has_report)
        amounts = household_capital_amounts(group, period, parameters, p, ~covered)
        property_pool, financial_pool = (
            valued_household_sources(
                group,
                period,
                p,
                {
                    source: amount
                    for source, amount in amounts.items()
                    if (source in p.property_sources) == is_property
                },
            )
            for is_property in (True, False)
        )
        # The household sources never include a Lifetime ISA, so subtract only
        # the rest of a record from them. Value it to the penny for each holder,
        # as the record does.
        lifetime_isa = valued_person_capital(
            benunit,
            period,
            parameters,
            p,
            claimant_or_partner,
            only=("lifetime_isa_countable_capital",),
        )
        # Count each family's record once, at its first member.
        reported_in_household = group.sum(
            benunit.project(
                where(has_report, max_(0, reported_capital - lifetime_isa), 0)
            )
            * (benunit.members_position == 0)
        )
        unreported_pool = where(
            reported_in_household > 0,
            max_(0, financial_pool - reported_in_household),
            financial_pool,
        )
        person_capital = valued_person_capital(
            benunit, period, parameters, p, claimant_or_partner
        )

        def unit_share(pool, sharing):
            """Share a household pool by claimant and partner counts."""
            adults = claimant_or_partner & sharing
            return (
                household.transform_and_bubble_up(pool)
                * benunit.sum(adults)
                / household.transform_and_bubble_up(max_(1, group.sum(adults)))
            )

        # SI 2006/214 reg 44(1) and SI 2006/213 reg 44(1) count the whole of
        # the claimant's own capital, with a partner's (regs 23 and 25).
        own_capital = where(
            has_report,
            reported_capital,
            unit_share(unreported_pool, ~benunit.project(has_report)) + person_capital,
        ) + unit_share(property_pool, True)
        # A complete assessment does not identify how much of either pool
        # belongs to this family. Leave the other families' shares alone.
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
