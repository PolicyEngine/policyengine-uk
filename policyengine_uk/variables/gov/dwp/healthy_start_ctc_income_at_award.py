from policyengine_uk.model_api import *


class healthy_start_ctc_income_at_award(Variable):
    value_type = float
    entity = BenUnit
    definition_period = YEAR
    unit = GBP
    default_value = -1
    label = "Relevant income at the Child Tax Credit award for Healthy Start"
    documentation = (
        "The relevant income determined when the Child Tax Credit award was made, or -1 when unavailable. "
        "When the award income is unavailable, the model estimates it from current-year "
        "Tax Credit income before any passport lifts the Tax Credit means test."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2005/3262/regulation/3",
        "https://www.legislation.gov.uk/nisr/2006/478/regulation/4",
        "https://www.legislation.gov.uk/ukpga/2002/21/section/7",
    )

    def formula(benunit, period, parameters):
        return benunit.filled_array(-1)
