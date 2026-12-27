from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_ahdb_sheep_slaughterer_head(Variable):
    value_type = float
    entity = Firm
    label = "AHDB levy: sheep slaughterer or exporter head"
    documentation = (
        "Number of sheep slaughtered at the firm's slaughterhouse, or exported "
        "live by the firm, on which the AHDB slaughterer or exporter levy is "
        "charged, in the model year, in England. Defaults to 0."
    )
    definition_period = YEAR
    default_value = 0
    hidden_input = True
    reference = ("https://www.legislation.gov.uk/uksi/2008/576/schedule/3/part/2",)
