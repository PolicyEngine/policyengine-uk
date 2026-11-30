from policyengine_uk.model_api import *


class council_tax_reduction_maximum_eligible_liability(Variable):
    value_type = float
    entity = Household
    label = "Household council tax before Council Tax Reduction"
    documentation = (
        "The household's annual council tax bill after any discounts and "
        "before Council Tax Reduction. Award formulas apportion the bill "
        "and apply any scheme limits and non-dependant deductions separately."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2012/2885/schedule/1/paragraph/7"

    def formula(household, period, parameters):
        return household("council_tax", period)
