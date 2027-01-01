from policyengine_uk.model_api import *
from policyengine_uk.utils.capital_valuation import (
    exact_amount,
    round_to_penny,
    uses_baseline_formula,
    household_capital_amounts,
    valued_household_sources,
    valued_person_capital,
)
from policyengine_uk.variables.gov.dwp.universal_credit.household_uc_company_holding_pool_scale import (
    reported_company_holders,
    valued_company_holding_deductions,
)
from policyengine_uk.variables.gov.dwp.universal_credit.household_uc_pool_company_holdings import (
    household_uc_pool_company_holdings,
)
from policyengine_uk.variables.gov.dwp.universal_credit.household_uc_reported_financial_capital import (
    household_uc_reported_financial_capital,
)


class uc_assessable_capital(Variable):
    value_type = float
    entity = BenUnit
    label = "Universal Credit assessable capital"
    documentation = (
        "Countable capital of the claimant and partner. An explicit nonnegative "
        "uc_reported_capital, including zero, replaces ordinary capital sources before "
        "the regulation 77 company substitution. Otherwise a nonnegative "
        "benunit_reported_capital replaces financial household and person-level "
        "proxies; it does not replace separately valued domestic, overseas or "
        "unclassified other property. The formula subtracts "
        "complete overrides, otherwise observed financial totals, net of "
        "person-level capital held outside the pool, from the household "
        "financial pool, and allocates the financial remainder by claimant and partner "
        "counts among units without either report. Under this inherited convention, "
        "another unit's financial report or complete override can change a "
        "missing-report unit's capital. The formula values property separately in the "
        "assessment year and allocates it across all claimant and partner adults, "
        "including non-UC units and complete-override units, whose shares it doesn't "
        "redistribute; other units' financial reports leave that allocation unchanged. "
        "These allocations assume ownership the data don't record, and no regulation "
        "sets them. Person-level proxies count only claimants and partners, not "
        "dependants. The formula subtracts each bounded cash and stocks and shares ISA "
        "balance from its household source and counts it in the holder's unit, except "
        "for the claimant and partner of a unit that reports its capital: it leaves "
        "their ISAs in the pool and subtracts the report, or those ISAs if they "
        "are more, as for their company holdings. Under regulation 77, it replaces disregarded company holdings with "
        "the claimant's or partner's share of company capital. Regulation 49(1) "
        "values the financial pool's sources whose sale would incur expenses "
        "(sale_expenses.sources: directly held shares, and all of an "
        "unitemised corporate_wealth) at 90%. The formula counts a stocks and "
        "shares ISA balance as it counts the part of share_like_capital it moves "
        "the balance out of: at its withdrawal value (ADM H1656-H1658) from "
        "share_like_capital_without_sale_expenses, and at 90% under a reform that "
        "takes stocks_and_shares_isa off "
        "gov.dwp.share_like_capital.without_sale_expenses, which moves the ISAs "
        "into share_like_capital_with_sale_expenses. The formula removes each "
        "disregarded holding from the gross share sources before valuation. "
        "The owner deducts the gross holding from a financial report and the "
        "source-valued holding from a complete override. For counted share "
        "sources, this value is the reduction from removing the gross holding "
        "before valuing the remaining shares. The formula rounds the "
        "regulation 49 valuation and capital tested against the limit to the "
        "nearest penny (regulation 6(1))."
    )
    definition_period = YEAR
    unit = GBP
    quantity_type = STOCK
    reference = (
        "https://www.legislation.gov.uk/ukpga/2012/5/section/5",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/18",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/49",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/77",
    )

    def formula(benunit, period, parameters):
        household = benunit.household
        p = parameters(period).gov.dwp.universal_credit.means_test.capital
        person = benunit.members
        claimant_or_partner = person("is_uc_claimant", period)
        # Leave reporting claimants' cash and stocks and shares ISAs in
        # the pool for the report deduction. Lifetime ISAs are outside
        # the pool and reduce that deduction instead.
        covered = reported_company_holders(person, period)
        group = household.reference_entity
        amounts = household_capital_amounts(group, period, parameters, p, ~covered)
        household_financial_capital = household.transform_and_bubble_up(
            valued_household_sources(group, period, p, amounts)
        )
        benunit_claimants = benunit.sum(claimant_or_partner)
        person_capital = valued_person_capital(
            benunit, period, parameters, p, claimant_or_partner
        )
        financial_report = exact_amount(benunit("benunit_reported_capital", period))
        complete_override = exact_amount(benunit("uc_reported_capital", period))
        unreported_claimants = household("household_uc_unreported_claimants", period)
        # Keep both deductions in float64 until they leave the pool.
        reported, uncovered, own_holding_value = valued_company_holding_deductions(
            group, period, parameters, p, amounts
        )
        own_holding_value = benunit.sum(
            where(person("is_benunit_head", period), own_holding_value, 0)
        )
        if not uses_baseline_formula(
            group, period, household_uc_reported_financial_capital
        ):
            reported = exact_amount(
                group("household_uc_reported_financial_capital", period)
            )
        if not uses_baseline_formula(group, period, household_uc_pool_company_holdings):
            uncovered = exact_amount(
                group("household_uc_pool_company_holdings", period)
            )
        pool_deduction = household.transform_and_bubble_up(reported + uncovered)
        residual_financial_capital = max_(
            0, household_financial_capital - pool_deduction
        )
        financial_proxy = where(
            unreported_claimants > 0,
            residual_financial_capital
            * benunit_claimants
            / max_(1, unreported_claimants),
            0,
        )
        own_holdings = benunit.sum(
            exact_amount(benunit.members("uc_company_holding_disregard", period))
            * claimant_or_partner
        )
        financial_capital = where(
            financial_report >= 0,
            max_(0, financial_report - own_holdings),
            financial_proxy + person_capital,
        )
        assessed_capital = where(
            complete_override >= 0,
            max_(
                0,
                complete_override - own_holding_value,
            ),
            financial_capital + exact_amount(benunit("uc_property_capital", period)),
        )
        company_capital = benunit.sum(
            exact_amount(benunit.members("uc_company_capital", period))
            * claimant_or_partner
        )
        # Round the capital tested against the limit under regulation 6(1).
        return round_to_penny(max_(0, assessed_capital) + company_capital, p.round_down)
