from policyengine_uk.model_api import *


class housing_benefit_childcare_work_exception(Variable):
    value_type = bool
    entity = BenUnit
    label = "Housing Benefit childcare work condition met by exception"
    definition_period = YEAR
    documentation = (
        "The family meets regulation 28 through a continuation or other "
        "exception not apparent from hours or disability payments. Enter only "
        "where the full work condition is met, including previous work and "
        "the 28-week limit where applicable. Used for the award-based "
        "extension of childcare eligibility."
    )
    reference = "https://www.legislation.gov.uk/uksi/2006/213/regulation/28"
