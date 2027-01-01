from policyengine_uk.model_api import *
from policyengine_uk.utils.household_subset import household_subset
from policyengine_uk.utils.income_tax import ALLOWANCES, employee_pension_relief
from policyengine_uk.variables.gov.dwp.pension_credit.pension_credit_earnings_income_tax import (
    person_variable_with_inputs,
)
from policyengine_uk.variables.gov.hmrc.pensions.low_earners_pension_payment import (
    CHOICES,
    PERSONAL_ALLOWANCE,
    TAX_RESULTS,
    entries_conflict,
    relief_at_source_rules,
    tax_after_reductions,
    tax_results_entered,
)


class personal_pension_relief_shortfall(Variable):
    value_type = float
    entity = Person
    label = "Basic-rate personal pension relief missing from the income tax saving"
    documentation = (
        "The part of relief at source not already represented by the model's "
        "deduction from taxable income. Excludes separate tax charges and "
        "additional higher-rate relief. Included in household benefits and "
        "government spending."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/2004/12/section/192"

    def formula_2015(person, period, parameters):
        personal = person("personal_pension_contributions", period)
        result = np.zeros(person.count)
        if not (personal > 0).any():
            return result
        relief = person("pension_contributions_relief", period)
        employee = employee_pension_relief(person, period, parameters)
        eligible = max_(0, min_(personal, relief - employee))
        active = eligible > 0
        if not active.any():
            return result

        if period.start.year < 2017:
            rate = parameters(period).gov.hmrc.income_tax.rates.uk.rates[0]
        else:
            rate, _, _ = relief_at_source_rules(person, period, parameters)
        basic = rate * eligible
        actual = tax_after_reductions(person, period)
        held = {name: person(name, period) for name in CHOICES}
        entered = tax_results_entered(person, period)
        # A supplied allowance describes entitlement, even when it is zero.
        # If both the component and total are entered, check the total
        # against the components. Always recalculate their allocation.
        keep = []
        if PERSONAL_ALLOWANCE in entered:
            held[PERSONAL_ALLOWANCE] = person(PERSONAL_ALLOWANCE, period)
            keep.append(PERSONAL_ALLOWANCE)
        elif ALLOWANCES in entered:
            keep.append(ALLOWANCES)
        if ALLOWANCES in entered:
            total = person(ALLOWANCES, period)
            active &= total >= relief
        if any(name not in keep for name in entered):
            active &= ~entries_conflict(person, period, entered, keep=keep)
        if not active.any():
            return result
        held["net_income"] = person("net_income", period)
        adjusted = person("adjusted_net_income", period)
        # Change one contributor per household so a partner keeps their own
        # deduction. Compare tax after Step 6, before any separate charges.
        rank = person.get_rank(person.household, result, condition=active)
        for position in range(int(rank[active].max()) + 1):
            selected = active & (rank == position)
            removed = where(selected, eligible, 0)
            inputs = {
                **held,
                "personal_pension_contributions": where(selected, 0, personal),
                "pension_contributions_relief": relief - removed,
                "adjusted_net_income": adjusted + removed,
            }
            if ALLOWANCES in entered:
                inputs[ALLOWANCES] = total - removed
            with household_subset(
                person.simulation, "personal_pension_relief_shortfall", selected
            ) as homes:
                without = person_variable_with_inputs(
                    homes.simulation,
                    period,
                    {name: homes.take(value) for name, value in inputs.items()},
                    tax_after_reductions,
                    recalculate=TAX_RESULTS,
                )
                saving = max_(0, homes.expand(without) - actual)
                result += where(selected, max_(0, basic - saving), 0)
        return np.round(result, 2)
