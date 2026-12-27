from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_hdv_co2_premium(Variable):
    value_type = float
    entity = Firm
    label = "Heavy-duty vehicle excess CO2 emissions premium"
    documentation = (
        "Excess CO2 emissions premium imposed by the Secretary of State on a "
        "manufacturer of new heavy-duty vehicles with excess CO2 emissions, "
        "paid into the Consolidated Fund (Regulation (EU) 2019/1242 art 8 as it "
        "stands in UK law). It is the firm-supplied excess emissions in "
        "gCO2/tkm (firm_hdv_excess_co2_emissions) times £3,830 for reporting "
        "periods 2025 to 2029 and £6,130 from 2030. Not modelled: the vehicle "
        "simulation data, the specific CO2 targets, emission credits and debts "
        "behind the excess. Whether the EU version applies in Northern "
        "Ireland instead was not checked. Zero before 2025."
    )
    definition_period = YEAR
    unit = GBP
    reference = ("https://www.legislation.gov.uk/eur/2019/1242/article/8",)

    def formula(firm, period, parameters):
        rate = parameters(period).gov.dft.hdv_co2_standards.excess_emissions_premium
        return max_(firm("firm_hdv_excess_co2_emissions", period), 0) * rate
