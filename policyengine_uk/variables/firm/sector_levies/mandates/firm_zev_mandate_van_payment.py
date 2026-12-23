from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_zev_mandate_van_payment(Variable):
    value_type = float
    entity = Firm
    label = "ZEV mandate van payment"
    documentation = (
        "Payment to the Secretary of State (as administrator) by a van "
        "manufacturer, or pool, that does not cover its non-zero-emission van "
        "registrations with allowances or credits under the ZEV mandate van "
        "registration trading scheme (SI 2023/1394 art 60; UK). It is the firm- "
        "supplied shortfall (firm_zev_van_allowance_shortfall) times the "
        "payment per unit: £9,000 for the 2024 scheme year and £15,000 for "
        "later scheme years (from 1 January 2026, SI 2025/1101, previously "
        "£18,000). The model year is read as the scheme year; the trading "
        "period ends with the 2030 scheme year. Not modelled: allocation of "
        "allowances (Schedule 6 shares are parameters), credits, banking, "
        "borrowing, trading, conversions and penalties."
    )
    definition_period = YEAR
    unit = GBP
    reference = ("https://www.legislation.gov.uk/uksi/2023/1394/article/60",)

    def formula(firm, period, parameters):
        rate = parameters(
            period
        ).gov.dft.vehicle_emissions_trading.vrts.payment_per_unit
        return max_(firm("firm_zev_van_allowance_shortfall", period), 0) * rate
