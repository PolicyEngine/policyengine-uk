from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_saf_ptl_buy_out(Variable):
    value_type = float
    entity = Firm
    label = "SAF mandate power-to-liquid buy-out"
    documentation = (
        "Buy-out amount paid to the Administrator (Department for Transport) by "
        "an obligated aviation fuel supplier for its power-to-liquid obligation "
        "shortfall (SI 2024/1187 art 21(9) step 3; UK): the firm-supplied "
        "shortfall in megajoules (firm_saf_ptl_obligation_shortfall_mj) times "
        "£0.145. The obligation is 0% until 2027, so in law there is no "
        "shortfall before 2028. Not modelled: the obligation calculation, "
        "certificates, trading, carry over and interest."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2024/1187/article/21",
        "https://www.legislation.gov.uk/uksi/2024/1187/article/3",
    )

    def formula(firm, period, parameters):
        rate = parameters(period).gov.dft.saf_mandate.ptl_buy_out_price
        return max_(firm("firm_saf_ptl_obligation_shortfall_mj", period), 0) * rate
