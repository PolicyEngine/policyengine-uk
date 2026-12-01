from policyengine_uk.model_api import *


class smi_last_uc_assessment_period_end(Variable):
    value_type = date
    entity = BenUnit
    definition_period = YEAR
    unit = "date"
    default_value = date(9999, 1, 1)
    label = "End of the last payable Universal Credit assessment period for Support for Mortgage Interest"
    documentation = (
        "Supply the last day of the final assessment period that qualifies "
        "for Support for Mortgage Interest when the dated award ends in "
        "the tax year. The model otherwise continues the assessment periods "
        "to the end of the tax year."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2017/725/regulation/9/2026-04-06",
        "https://www.legislation.gov.uk/nisr/2017/176/regulation/9/2026-04-06",
    )
