from policyengine_uk.model_api import *
from policyengine_uk.programs import uprated_benefit_variables
from policyengine_uk.variables.household.income.hbai_household_net_income import (
    HBAI_HOUSEHOLD_NET_INCOME_ADDS,
    HBAI_HOUSEHOLD_NET_INCOME_SUBTRACTS,
)


class hbai_household_net_income_before_reset_to_zero(Variable):
    value_type = float
    entity = Household
    label = "Household net income (HBAI definition) before a negative income is reset to zero"
    documentation = (
        "HBAI household net income before housing costs, before HBAI resets a "
        "negative figure to zero. It can be negative: self-employment losses "
        "count as negative income, and deductions such as Council Tax, Income "
        "Tax, pension contributions and maintenance paid can exceed income. "
        "hbai_household_net_income is this figure reset to zero "
        "when negative. Use this variable for a household's actual budget "
        "constraint (marginal rates, labour supply responses) and to diagnose "
        "negative incomes. Each benefit uprating rate a reform sets adds that "
        "rate times the listed benefits it covers, as in household_benefits."
    )
    unit = GBP
    definition_period = YEAR
    reference = "https://www.gov.uk/government/statistics/households-below-average-income-for-financial-years-ending-1995-to-2025/households-below-average-income-background-information-and-methodology-report-fye-2025#negative-incomes"

    def formula(household, period, parameters):
        contrib = parameters(period).gov.contrib
        adds = HBAI_HOUSEHOLD_NET_INCOME_ADDS
        subtracts = HBAI_HOUSEHOLD_NET_INCOME_SUBTRACTS
        if contrib.abolish_council_tax:
            adds = [a for a in adds if a != "council_tax_benefit"]
            subtracts = [
                s
                for s in subtracts
                if s not in ("council_tax", "scottish_high_value_council_tax")
            ]
        # household_benefits pays households these amounts, so they are income.
        uprating = contrib.benefit_uprating
        general_benefits = add(
            household, period, uprated_benefit_variables(adds, "all")
        )
        non_sp_benefits = add(
            household, period, uprated_benefit_variables(adds, "non_sp")
        )
        return (
            add(household, period, adds)
            + general_benefits * uprating.all
            + non_sp_benefits * uprating.non_sp
            - add(household, period, subtracts)
        )
