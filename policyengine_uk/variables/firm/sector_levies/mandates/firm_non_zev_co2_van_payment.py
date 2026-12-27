from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_non_zev_co2_van_payment(Variable):
    value_type = float
    entity = Firm
    label = "Non-ZEV van CO2 scheme payment"
    documentation = (
        "Payment to the Secretary of State by a van manufacturer that does not "
        "cover its van CO2 trading scheme (VCTS) activity with VCTS allowances "
        "(SI 2023/1394 art 71; UK): £86 for each gram of CO2 per km per van not "
        "covered, times the firm-supplied shortfall "
        "(firm_non_zev_co2_van_shortfall). The model year is read as the scheme "
        "year; the trading period ends with the 2030 scheme year. Not modelled: "
        "baseline allocation, trading, conversions and penalties."
    )
    definition_period = YEAR
    unit = GBP
    reference = ("https://www.legislation.gov.uk/uksi/2023/1394/article/71",)

    def formula(firm, period, parameters):
        rate = parameters(
            period
        ).gov.dft.vehicle_emissions_trading.vcts.payment_per_unit
        return max_(firm("firm_non_zev_co2_van_shortfall", period), 0) * rate
