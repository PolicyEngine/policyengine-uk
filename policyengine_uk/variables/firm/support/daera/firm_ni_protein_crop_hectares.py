from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_ni_protein_crop_hectares(Variable):
    value_type = float
    entity = Firm
    label = "Hectares claimed under the Pilot Protein Crop Scheme"
    documentation = (
        "Hectares of peas, beans or lupins the firm claims for under "
        "Northern Ireland's Pilot Protein Crop Scheme in the scheme "
        "(calendar) year. Read by firm_ni_protein_crop_receipt. Defaults "
        "to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = "ha"
    reference = "https://www.daera-ni.gov.uk/articles/sap-payment-schemes"
