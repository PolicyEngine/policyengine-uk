from policyengine_uk.model_api import *


class smi_uc_assessment_period_start_day(Variable):
    value_type = int
    entity = BenUnit
    definition_period = YEAR
    label = "Regular start day of the Universal Credit assessment period"
    documentation = (
        "Supply the regular day of the month when the first payable assessment "
        "period starts on a different day under the short-month rules. "
        "Otherwise the model takes the day from the first payable start date."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/21/2026-04-06",
        "https://www.legislation.gov.uk/nisr/2016/216/regulation/22/2026-04-06",
    )
