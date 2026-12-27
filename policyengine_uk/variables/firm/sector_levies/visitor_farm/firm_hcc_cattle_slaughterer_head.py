from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_hcc_cattle_slaughterer_head(Variable):
    value_type = float
    entity = Firm
    label = "Welsh red meat levy: cattle slaughterer or exporter head"
    documentation = (
        "Number of cattle (other than calves) slaughtered at the firm's "
        "slaughterhouse, or exported live by the firm, on which the Welsh red "
        "meat slaughterer or exporter levy is charged, in the model year, in "
        "Wales. Defaults to 0."
    )
    definition_period = YEAR
    default_value = 0
    hidden_input = True
    reference = ("https://www.legislation.gov.uk/mwa/2010/3/schedule/2/part/1",)
