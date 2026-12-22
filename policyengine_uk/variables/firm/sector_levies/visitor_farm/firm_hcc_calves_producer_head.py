from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_hcc_calves_producer_head(Variable):
    value_type = float
    entity = Firm
    label = "Welsh red meat levy: calves producer head"
    documentation = (
        "Number of calves (under six months old if exported, or a dressed "
        "slaughter weight under 68kg) the firm produced (as the person keeping "
        "them before slaughter or live export) on which the Welsh red meat "
        "producer levy is charged, in the model year, in Wales. Defaults to 0."
    )
    definition_period = YEAR
    default_value = 0
    hidden_input = True
    reference = ("https://www.legislation.gov.uk/mwa/2010/3/schedule/2/part/1",)
