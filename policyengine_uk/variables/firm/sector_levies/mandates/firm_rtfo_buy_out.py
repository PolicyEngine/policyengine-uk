from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_rtfo_buy_out(Variable):
    value_type = float
    entity = Firm
    label = "RTFO main obligation buy-out"
    documentation = (
        "Buy-out amount paid to the RTFO Administrator (Department for "
        "Transport) by an obligated supplier of road and non-road mobile "
        "machinery fuel (450,000 litres or more in the obligation period) for "
        "its main obligation shortfall (SI 2007/3072 art 21(6),(7) step 4; UK): "
        "the firm-supplied shortfall in litres "
        "(firm_rtfo_main_obligation_shortfall_litres) times £0.50 (£0.30 for "
        "obligation periods to 2020). The model year is the obligation period "
        "(calendar year); payment is due by 26 October of the following year. "
        "Not modelled: the obligated amount and percentages (parameters for "
        "reference and reform), certificate issue, trading and carry over, the "
        "crop cap, interest on late payment, and redistribution of buy-out "
        "funds to certificate holders."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2007/3072/article/21",
        "https://www.legislation.gov.uk/uksi/2007/3072/article/4",
    )

    def formula(firm, period, parameters):
        rate = parameters(period).gov.dft.rtfo.main_obligation_buy_out_price
        return (
            max_(firm("firm_rtfo_main_obligation_shortfall_litres", period), 0) * rate
        )
