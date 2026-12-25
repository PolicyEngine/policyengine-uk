from policyengine_uk.model_api import *


class is_guarantee_credit_eligible(Variable):
    label = "Guarantee Credit eligible"
    entity = BenUnit
    definition_period = YEAR
    value_type = bool
    reference = (
        "https://www.legislation.gov.uk/ukpga/2002/16/section/2",
        "https://www.legislation.gov.uk/nia/2002/14/section/2",
    )

    def formula(benunit, period, parameters):
        # Work out both here, before the shortfall reads them. The guarantee's
        # carer addition and the income can lead to another family's Pension
        # Credit, and one more step in each such loop could pass Python's limit
        # on nested calls.
        benunit("pension_credit_income", period)
        benunit("minimum_guarantee", period)
        # Section 2(1): income does not exceed the guarantee.
        return benunit("guarantee_credit_shortfall", period) >= 0
