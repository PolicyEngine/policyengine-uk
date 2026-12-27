from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_qms_calves_producer_head(Variable):
    value_type = float
    entity = Firm
    label = "Quality Meat Scotland levy: calves producer head"
    documentation = (
        "Number of calves (under six months old if exported, or a dressed "
        "slaughter weight under 68kg) the firm produced (as the person keeping "
        "them before slaughter or live export) on which the Quality Meat "
        "Scotland producer levy is charged, in the model year, in Scotland. "
        "Defaults to 0."
    )
    definition_period = YEAR
    default_value = 0
    hidden_input = True
    reference = (
        "https://www.legislation.gov.uk/ssi/2008/77/schedule/3/paragraph/7",
        "https://www.legislation.gov.uk/ssi/2008/77/schedule/3/paragraph/8",
    )
