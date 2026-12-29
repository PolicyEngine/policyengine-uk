from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *
from policyengine_uk.utils.energy_levies import electricity_mwh, in_northern_ireland


class firm_aahedc_charge_borne(Variable):
    value_type = float
    entity = Firm
    label = "Assistance for Areas with High Electricity Distribution Costs charge borne by the firm"
    documentation = (
        "The Assistance for Areas with High Electricity Distribution Costs "
        "(Hydro Benefit) charge in the price of the electricity the firm "
        "buys: its megawatt hours (firm_electricity_kwh) times "
        "gov.desnz.aahedc.tariff. Licensed suppliers pay it to the National "
        "Energy System Operator on all the electricity they supply in Great "
        "Britain, and the firm bears it through its bill. NESO's letters "
        "name no exemption and the EII and BICS instruments do not amend this "
        "charge, so the model applies none. Great Britain only: 0 in Northern Ireland. The "
        "model starts in 2023-24."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/2004/20/section/184"

    def formula(firm, period, parameters):
        tariff = parameters(period).gov.desnz.aahedc.tariff
        mwh = electricity_mwh(firm, period)
        return where(in_northern_ireland(firm, period), 0, mwh * tariff)
