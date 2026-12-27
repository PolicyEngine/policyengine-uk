from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_rtfo_development_fuel_buy_out(Variable):
    value_type = float
    entity = Firm
    label = "RTFO development fuel buy-out"
    documentation = (
        "Buy-out amount paid to the RTFO Administrator (Department for "
        "Transport) by an obligated supplier for its development fuel target "
        "shortfall (SI 2007/3072 art 21(7) step 3; UK): the firm-supplied "
        "shortfall in litres (firm_rtfo_development_fuel_shortfall_litres) "
        "times £0.80. The model year is the obligation period (calendar year). "
        "Not modelled: the target calculation, development fuel certificates, "
        "trading and carry over, and interest on late payment."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2007/3072/article/21",
        "https://www.legislation.gov.uk/uksi/2007/3072/article/4",
    )

    def formula(firm, period, parameters):
        rate = parameters(period).gov.dft.rtfo.development_fuel_buy_out_price
        return (
            max_(firm("firm_rtfo_development_fuel_shortfall_litres", period), 0) * rate
        )
