from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_qms_calves_slaughterer_head(Variable):
    value_type = float
    entity = Firm
    label = "Quality Meat Scotland levy: calves slaughterer or exporter head"
    documentation = (
        "Number of calves (under six months old if exported, or a dressed "
        "slaughter weight under 68kg) slaughtered at the firm's slaughterhouse, "
        "or exported live by the firm, on which the Quality Meat Scotland "
        "slaughterer or exporter levy is charged, in the model year, in "
        "Scotland. Defaults to 0."
    )
    definition_period = YEAR
    default_value = 0
    hidden_input = True
    reference = (
        "https://www.legislation.gov.uk/ssi/2008/77/schedule/3/paragraph/7",
        "https://www.legislation.gov.uk/ssi/2008/77/schedule/3/paragraph/8",
    )
