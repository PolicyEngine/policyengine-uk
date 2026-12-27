from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_fuel_duty_marine_voyages_relief(Variable):
    value_type = float
    entity = Firm
    label = "Marine voyages fuel duty relief on the firm's red diesel (memo)"
    documentation = (
        "Memo line: the repayment of the duty actually paid on fuel used in "
        "a vessel used for a commercial purpose on marine voyages "
        "(Hydrocarbon Oil Duties (Marine Voyages Reliefs) Regulations 1996; "
        "HMRC Notice 263). For red diesel that is the rebated rate, "
        "gov.hmrc.fuel_duty.rebated_gas_oil, times "
        "firm_fuel_duty_marine_voyage_litres. Those litres are not in "
        "firm_rebated_gas_oil_litres and bear no net duty, so nothing is "
        "taken off firm_fuel_duty_borne; this line is in no total and is not "
        "support. Not modelled: relief on fully duty-paid fuel. Negative "
        "inputs count as 0."
    )
    definition_period = YEAR
    unit = GBP
    reference = [
        dict(
            title="HMRC, Relief from fuel duty for marine voyages (Notice 263)",
            href="https://www.gov.uk/guidance/relief-from-fuel-duty-for-marine-voyages-notice-263",
        ),
    ]

    def formula(firm, period, parameters):
        p = parameters(period).gov.hmrc.fuel_duty
        litres = max_(firm("firm_fuel_duty_marine_voyage_litres", period), 0)
        return litres * p.rebated_gas_oil
