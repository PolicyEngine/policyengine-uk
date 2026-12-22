from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_non_zev_co2_car_payment(Variable):
    value_type = float
    entity = Firm
    label = "Non-ZEV car CO2 scheme payment"
    documentation = (
        "Payment to the Secretary of State by a manufacturer of 1,000 or more "
        "non-zero-emission cars a year that does not cover its car CO2 trading "
        "scheme (CCTS) activity with CCTS allowances (SI 2023/1394 art 39; UK): "
        "£86 for each gram of CO2 per km per car not covered, times the firm- "
        "supplied shortfall (firm_non_zev_co2_car_shortfall). The model year is "
        "read as the scheme year; the trading period ends with the 2030 scheme "
        "year. Not modelled: baseline allowance allocation (Schedule 1), "
        "trading, conversion from CRTS allowances and penalties."
    )
    definition_period = YEAR
    unit = GBP
    reference = ("https://www.legislation.gov.uk/uksi/2023/1394/article/39",)

    def formula(firm, period, parameters):
        rate = parameters(
            period
        ).gov.dft.vehicle_emissions_trading.ccts.payment_per_unit
        return max_(firm("firm_non_zev_co2_car_shortfall", period), 0) * rate
