from policyengine_uk.model_api import *


class state_pension_increase_in_payment(Variable):
    value_type = float
    default_value = -1
    entity = Person
    definition_period = YEAR
    unit = GBP
    label = "State Pension deferral increase already in payment"
    documentation = (
        "Annual deferral increase included in state_pension_reported. "
        "It is capped at the report. In later years it rises with prices until "
        "replaced. The flat part follows the full rate, the additional "
        "pension follows prices and the age addition stays fixed. "
        "Leave it out to calculate from state_pension_weeks_deferred. "
        "Use weeks only with a pension before the increase. For a total in "
        "payment, enter the annual increase it contains, including zero if "
        "none is due. This overrides weeks from that year onwards. For "
        "£15,600 in 2026 including £1,560, enter £1,560 as "
        "state_pension_increase_in_payment even if 108 weeks are recorded. "
        "After £11,973 and 108 weeks in 2025, report £14,038.96 in 2026 "
        "with £1,491.36 already included if the rest is £12,547.60."
    )
    reference = (
        "https://www.legislation.gov.uk/ukpga/1992/5/section/150",
        "https://www.legislation.gov.uk/ukpga/2014/19/section/17",
    )
