from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_zev_mandate_car_payment(Variable):
    value_type = float
    entity = Firm
    label = "ZEV mandate car payment"
    documentation = (
        "Payment to the Secretary of State (as administrator) by a car "
        "manufacturer, or pool, that does not cover its non-zero-emission car "
        "registrations with allowances or credits under the ZEV mandate car "
        "registration trading scheme (Vehicle Emissions Trading Schemes Order "
        "2023, SI 2023/1394, art 28; UK). It is the firm-supplied shortfall "
        "(firm_zev_car_allowance_shortfall) times the payment per unit: £15,000 "
        "for the 2024 scheme year and £12,000 for later scheme years (from 1 "
        "January 2026, SI 2025/1101). The model year is read as the scheme year "
        "(calendar year); the payment falls due in the following year. The "
        "trading period ends with the 2030 scheme year. Not modelled: "
        "allocation of allowances (the non-ZEV shares in Schedule 6 are "
        "parameters for reference and reform), credits, banking, borrowing, "
        "trading between manufacturers, conversion between schemes and "
        "penalties."
    )
    definition_period = YEAR
    unit = GBP
    reference = ("https://www.legislation.gov.uk/uksi/2023/1394/article/28",)

    def formula(firm, period, parameters):
        rate = parameters(
            period
        ).gov.dft.vehicle_emissions_trading.crts.payment_per_unit
        return max_(firm("firm_zev_car_allowance_shortfall", period), 0) * rate
