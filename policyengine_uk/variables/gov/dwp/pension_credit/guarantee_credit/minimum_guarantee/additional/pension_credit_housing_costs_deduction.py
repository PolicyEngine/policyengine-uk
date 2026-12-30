from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.pension_credit.guarantee_credit.minimum_guarantee.additional._housing_costs_non_dependants import (
    NonDependants,
    claimant_exempts_everyone,
    deduction_for_each_person,
)


class pension_credit_housing_costs_deduction(Variable):
    label = "Pension Credit non-dependant deduction before sharing with a loan"
    entity = BenUnit
    definition_period = YEAR
    value_type = float
    # Preserve the precision of the sum until it comes off the costs.
    dtype = np.float64
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2002/1792/schedule/II/paragraph/14"

    def formula(benunit, period, parameters):
        costs = max_(0, benunit("pension_credit_eligible_housing_costs", period))
        if not costs.any():
            return costs
        limits = parameters(
            period
        ).gov.dwp.pension_credit.guarantee_credit.non_dependant_deduction
        non_dependants = NonDependants(benunit, period, costs, limits)
        if not non_dependants.any.any():
            return benunit.empty_array()
        # Other families' awards can read the addition. Hold it at zero
        # while identifying the people who bring a deduction.
        with benunit.simulation.temporary_branch("pc_non_dependants") as branch:
            branch.set_input(
                "housing_costs_minimum_guarantee_addition",
                period,
                np.zeros(benunit.count),
            )
            amounts = deduction_for_each_person(
                benunit, branch.populations["benunit"], period, limits, costs > 0
            )
        deduction = non_dependants.deductions(amounts)
        return where(claimant_exempts_everyone(benunit, period), 0, deduction)
