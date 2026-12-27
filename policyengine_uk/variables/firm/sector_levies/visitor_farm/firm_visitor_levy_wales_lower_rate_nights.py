from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_visitor_levy_wales_lower_rate_nights(Variable):
    value_type = float
    entity = Firm
    label = "Person-nights at the Welsh visitor levy lower rate"
    documentation = (
        "Number of persons times nights of overnight stays in the firm's "
        "visitor accommodation that are liable to the Welsh visitor levy at the "
        "lower rate (camping pitches and areas, and dormitory or other rooms "
        "normally shared with people under separate contracts, s33), after "
        "exemptions such as under-18s. Defaults to 0."
    )
    definition_period = YEAR
    default_value = 0
    hidden_input = True
    reference = (
        "https://www.legislation.gov.uk/asc/2025/5/section/32",
        "https://www.legislation.gov.uk/asc/2025/5/section/33",
    )
