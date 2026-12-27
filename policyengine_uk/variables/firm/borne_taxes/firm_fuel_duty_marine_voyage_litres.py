from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_fuel_duty_marine_voyage_litres(Variable):
    label = "Red diesel used on marine voyages"
    documentation = (
        "Litres of rebated gas oil (red diesel) the firm uses in the year in a "
        "vessel used for a commercial purpose on marine voyages (not a private "
        "pleasure craft, and not on inland waters). The duty actually paid on "
        "it is repaid (Hydrocarbon Oil Duties (Marine Voyages Reliefs) "
        "Regulations 1996; HMRC Notice 263), so it bears no net duty and adds "
        "nothing to firm_fuel_duty_borne: leave it out of "
        "firm_rebated_gas_oil_litres. The value of the repayment is the memo "
        "line firm_fuel_duty_marine_voyages_relief. Leave out oil taken "
        "duty-free from a warehouse, which is in no fuel input, and fully "
        "duty-paid fuel, whose relief is not modelled. Defaults to 0."
    )
    entity = Firm
    definition_period = YEAR
    hidden_input = True
    value_type = float
    unit = "litre"
    reference = "https://www.gov.uk/guidance/relief-from-fuel-duty-for-marine-voyages-notice-263"
