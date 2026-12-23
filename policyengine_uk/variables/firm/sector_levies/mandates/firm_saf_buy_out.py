from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_saf_buy_out(Variable):
    value_type = float
    entity = Firm
    label = "SAF mandate main obligation buy-out"
    documentation = (
        "Buy-out amount paid to the Administrator (Department for Transport) by "
        "a supplier of relevant aviation turbine fuel (15.9 TJ or more in the "
        "obligation period) for its SAF main obligation shortfall (SI 2024/1187 "
        "art 21(8),(9) step 4; UK): the firm-supplied shortfall in megajoules "
        "(firm_saf_main_obligation_shortfall_mj) times £0.137. The model year "
        "is the obligation period (calendar year, from 2025); payment falls in "
        "the following year. Not modelled: the obligated amount and percentages "
        "(parameters for reference and reform), SAF certificates, trading, "
        "carry over (up to 25%), the cap on fuel from segregated oils and fats, "
        "and interest on late payment."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2024/1187/article/21",
        "https://www.legislation.gov.uk/uksi/2024/1187/article/3",
    )

    def formula(firm, period, parameters):
        rate = parameters(period).gov.dft.saf_mandate.main_obligation_buy_out_price
        return max_(firm("firm_saf_main_obligation_shortfall_mj", period), 0) * rate
