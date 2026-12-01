from policyengine_uk.model_api import *


class uc_maximum_amount(Variable):
    value_type = float
    entity = BenUnit
    label = "maximum Universal Credit amount"
    documentation = (
        "Maximum award before income deductions, summed over the number of "
        "assessment periods in the award."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "is_uc_eligible"

    def formula(benunit, period, parameters):
        annual_amount = add(
            benunit,
            period,
            [
                "uc_standard_allowance",
                "uc_child_element",
                "uc_disability_elements",
                "uc_carer_element",
                "uc_housing_costs_element",
                "uc_childcare_element",
            ],
        )
        award_periods = np.clip(
            benunit("uc_assessment_periods_in_award", period), 0, MONTHS_IN_YEAR
        )
        return annual_amount * (award_periods / MONTHS_IN_YEAR)
