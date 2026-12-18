from contextlib import nullcontext

from policyengine_uk.model_api import *
from policyengine_uk.utils.capital_valuation import (
    exact_amount,
    household_capital_amounts,
    round_to_penny,
    valued_household_sources,
    valued_person_capital,
)
from policyengine_uk.utils.supplied_inputs import uses_outside_definition
from policyengine_uk.variables.gov.dwp.pension_credit.pension_credit_deemed_income import (
    deemed_income_from_capital,
)


def entitlement_at_capital(benunit, period, capital):
    """Calculate the entitlement with this capital on a temporary branch."""
    simulation = benunit.simulation
    name = "pension_credit_capital_rounding"
    while name in simulation.branches or name == simulation.branch_name:
        name += "_"
    branch = simulation.get_branch(name)
    try:
        reported_view = getattr(branch, "_disposable_reported_benefit_context", None)
        context = reported_view(period) if reported_view is not None else nullcontext()
        with context:
            # Core rejects NaN inputs. A missing capital row has no upward
            # candidate, so pad only the temporary inputs for those rows.
            branch.set_input(
                "pension_credit_assessable_capital",
                period,
                where(np.isnan(capital), 0, capital),
            )
            return branch.populations["benunit"]("pension_credit_entitlement", period)
    finally:
        simulation.branches.pop(name, None)


class pension_credit_assessable_capital(Variable):
    value_type = float
    entity = BenUnit
    label = "Pension Credit assessable capital"
    documentation = (
        "Pension Credit capital counted from the configured capital sources. "
        "The formula values each household source, less the ISA balances it "
        "counts in their holders' own benunits, at market value less 10% where a sale would incur "
        "expenses and less any debt secured on it (reg. 19), and values each "
        "such ISA balance as it values that household source. "
        "The "
        "formula allocates the household remainder only across the household's "
        "pension-age adults, so unrelated working-age adults leave a pensioner "
        "couple's share undiluted. The formula counts person-level sources, such as a "
        "Lifetime ISA and the cash and stocks and shares ISAs, only in the holder's "
        "own benunit and only for its claimant or partner (is_claimant_or_partner), "
        "and excludes dependants' capital. It subtracts the ISA balances from the "
        "household capital before allocating the remainder. A nonnegative "
        "`pension_credit_reported_capital` replaces the whole assessment. Otherwise a "
        "nonnegative `benunit_reported_capital` replaces the financial sources only, "
        "and the formula adds the unit's share of the separately valued land and "
        "property. The "
        "formula does not subtract another unit's capital report from the household "
        "remainder before allocating that remainder. The report and household sources "
        "measure different amounts. Under regulation 24A, the assessment rounds "
        "fractions of a penny up when the resulting capital increases Pension "
        "Credit entitlement under the active calculation. Otherwise it rounds down."
    )
    definition_period = YEAR
    unit = GBP
    quantity_type = STOCK

    def formula(benunit, period, parameters):
        person = benunit.members
        p = parameters(period).gov.dwp.pension_credit.income.capital
        household = benunit.household
        group = household.reference_entity
        amounts = household_capital_amounts(group, period, parameters, p)
        claimant_or_partner = person("is_claimant_or_partner", period)
        any_pension_age = benunit.any(
            person("has_attained_state_pension_credit_qualifying_age", period)
        )
        benunit_pension_age_adults = benunit.sum(
            person("has_attained_state_pension_credit_qualifying_age", period)
        )
        household_pension_age_adults = benunit.max(
            person.household.sum(
                person.household.members(
                    "has_attained_state_pension_credit_qualifying_age", period
                )
            )
        )
        adult_divisor = max_(1, household_pension_age_adults)
        reported_capital = exact_amount(
            benunit("pension_credit_reported_capital", period)
        )
        financial_report = exact_amount(benunit("benunit_reported_capital", period))
        property_amounts = {
            source: amount
            for source, amount in amounts.items()
            if source in p.property_sources
        }

        def assess(round_up=False):
            def unit_share(sources):
                pool = household.transform_and_bubble_up(
                    valued_household_sources(group, period, p, sources, round_up)
                )
                return pool * benunit_pension_age_adults / adult_divisor

            person_capital = valued_person_capital(
                benunit, period, parameters, p, claimant_or_partner, round_up
            )
            assessed_capital = where(
                reported_capital >= 0,
                reported_capital,
                where(
                    financial_report >= 0,
                    financial_report + unit_share(property_amounts),
                    unit_share(amounts) + person_capital,
                ),
            )
            return round_to_penny(
                where(any_pension_age, max_(0, assessed_capital), 0),
                p.round_down,
                round_up,
            )

        lower = assess()
        if not p.round_down:
            return lower

        upper = assess(round_up=True)
        # Compare what the formulas can read after Core stores the candidates.
        lower = lower.astype(np.float32)
        upper = upper.astype(np.float32)
        candidates = upper > lower
        if not candidates.any():
            return lower

        # The model's own Pension Credit reads capital only through deemed
        # income, so a penny matters only where it moves that. The awards take
        # two more calculations of Pension Credit to compare, so do it only
        # there, or where a reform's variable may read capital another way.
        moves_deemed_income = deemed_income_from_capital(
            lower, p
        ) != deemed_income_from_capital(upper, p)
        if not (candidates & moves_deemed_income).any() and not (
            uses_outside_definition(benunit)
        ):
            return lower

        # Regulation 24A chooses the result that increases entitlement.
        # Deemed income can increase Savings Credit even as it reduces
        # Guarantee Credit, so compare the combined award before take-up.
        lower_award = entitlement_at_capital(benunit, period, lower)
        upper_award = entitlement_at_capital(benunit, period, upper)
        return where(candidates & (upper_award > lower_award), upper, lower)
