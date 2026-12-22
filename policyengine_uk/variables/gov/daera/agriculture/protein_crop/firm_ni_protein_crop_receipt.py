from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_ni_protein_crop_receipt(Variable):
    value_type = float
    entity = Firm
    label = "Pilot Protein Crop Scheme payments received by the firm"
    documentation = (
        "Northern Ireland's Pilot Protein Crop Scheme. DAERA pays it from "
        "Exchequer funds (the devolved budget). Formula: hectares of protein "
        "crop (firm_ni_protein_crop_hectares, floored at 0) times "
        "gov.daera.agriculture.protein_crop.rate (£330), or 0 if the area is "
        "below minimum_area (0.3 ha). The model year reads the scheme "
        "(calendar) year. The page does not say when the £330 rate started, "
        "so the rate is 0 before the 2026 scheme year (not verified, not a "
        "finding that nothing was paid); the pilot ends with the 2027 scheme "
        "year, so the rate is 0 from 2028. Not modelled: the "
        "scheme-wide maximum supported area of 1,300 ha, which the page does "
        "not say how it applies. The payment is a taxable trading receipt; "
        "it is not netted off any tax."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.daera-ni.gov.uk/articles/sap-payment-schemes"

    def formula(firm, period, parameters):
        p = parameters(period).gov.daera.agriculture.protein_crop
        hectares = max_(firm("firm_ni_protein_crop_hectares", period), 0)
        return where(hectares >= p.minimum_area, hectares * p.rate, 0)
