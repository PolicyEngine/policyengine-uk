from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_clean_heat_payment_in_lieu(Variable):
    value_type = float
    entity = Firm
    label = "Clean Heat Market Mechanism payment"
    documentation = (
        "Payment to the Environment Agency (as administrator, paid into the "
        "Consolidated Fund) by a supplier of gas or oil boilers that has too "
        "few heat pump certificates to meet its low-carbon heat target for a "
        "scheme year (SI 2025/81 reg 28; UK): £500 for each unmet unit, due by "
        "30 November after the scheme year. It is the firm-supplied unmet units "
        "(firm_clean_heat_unmet_target_units) times the rate. Scheme years run "
        "2025 to 2028; the payment is 0 from the 2029 scheme year and before "
        "April 2025. Not modelled: the target calculation (the rate and "
        "thresholds are parameters for reference and reform), certificates from "
        "heat pump installations, trading, carry over and carry forward, and "
        "penalties (£4,000 per unit if the payment is not made)."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2025/81/regulation/28",
        "https://www.legislation.gov.uk/uksi/2025/81/regulation/12",
    )

    def formula(firm, period, parameters):
        rate = parameters(period).gov.desnz.clean_heat.payment_per_unmet_unit
        return max_(firm("firm_clean_heat_unmet_target_units", period), 0) * rate
