from policyengine_uk.model_api import *


class smi_completed_uc_assessment_periods(Variable):
    value_type = int
    entity = BenUnit
    definition_period = YEAR
    label = "Completed Universal Credit assessment periods for Support for Mortgage Interest"
    documentation = (
        "The number of consecutive Universal Credit assessment periods for "
        "which the benefit unit has already completed entitlement at the "
        "start of the modelled tax year. Supply the first payable assessment "
        "period start date to estimate loan payments starting in the year."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2017/725/regulation/2/2026-04-06",
        "https://www.legislation.gov.uk/nisr/2017/176/regulation/2/2026-04-06",
    )
