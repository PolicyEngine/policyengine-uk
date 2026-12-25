from policyengine_uk.model_api import *
from policyengine_uk.utils.single_precision import exact_pence
from policyengine_uk.variables.gov.dwp.pension_credit.guarantee_credit.minimum_guarantee.additional._housing_costs_non_dependants import (
    NonDependants,
    claimant_exempts_everyone,
    deduction_for_each_person,
)


# Awards that the deductions read, the ones that others depend on first. Read from
# the other end in 2015 to 2018, when tax credits and Income Support were open, the
# chain of calculations is longer than Python allows.
INNERMOST_FIRST = (
    "uc_individual_earned_income",
    "working_tax_credit",
    "pension_credit",
    "universal_credit_pre_benefit_cap",
)


class housing_costs_minimum_guarantee_addition(Variable):
    label = "Housing costs addition to the Pension Credit minimum guarantee"
    entity = BenUnit
    definition_period = YEAR
    value_type = float
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2002/1792/regulation/6",
        "https://www.legislation.gov.uk/uksi/2002/1792/schedule/II",
    )
    documentation = (
        "The eligible housing costs entered for the family, less a deduction for "
        "each adult non-dependant who lives with it (State Pension Credit "
        "Regulations 2002, Schedule II, paragraphs 1, 13 and 14). Families in the "
        "same home that each enter costs are joint occupiers: they bring no "
        "deduction for each other and share the deductions for the others by "
        "their costs."
    )

    def formula(benunit, period, parameters):
        costs = max_(0, benunit("pension_credit_eligible_housing_costs", period))
        if not costs.any():
            return costs
        # Paragraph 15: a fraction of a penny a week counts as a penny.
        weekly_cost_pence = np.ceil(exact_pence(costs) / WEEKS_IN_YEAR)
        rounded_costs = weekly_cost_pence * WEEKS_IN_YEAR / 100
        limits = parameters(
            period
        ).gov.dwp.pension_credit.guarantee_credit.non_dependant_deduction
        non_dependants = NonDependants(benunit, period, costs, limits)
        if not non_dependants.any.any():
            return rounded_costs
        # The deductions read other families' awards, which can read this
        # addition. Fix it at zero in a temporary branch, so that calculating
        # those awards cannot come back here.
        with benunit.simulation.temporary_branch("pc_non_dependants") as branch:
            branch.set_input(
                "housing_costs_minimum_guarantee_addition",
                period,
                np.zeros(benunit.count),
            )
            for name in __import__("builtins").__dict__.get("ORDER", INNERMOST_FIRST):
                branch.calculate(name, period)
            amounts = deduction_for_each_person(
                benunit, branch.populations["benunit"], period, limits, costs > 0
            )
        deduction = non_dependants.deductions(amounts)
        # Paragraph 14(6), then 14(1): the deduction can't exceed the costs.
        exempt = claimant_exempts_everyone(benunit, period)
        return where(exempt, rounded_costs, max_(0, rounded_costs - deduction))
