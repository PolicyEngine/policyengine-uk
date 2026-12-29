from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_epl_profits(Variable):
    value_type = float
    entity = Firm
    label = "Firm energy profits levy profits for the whole year"
    documentation = "The firm's levy profits for the whole year: its ring fence profits adjusted as the Energy (Oil and Gas) Profits Levy Act 2022 requires, after the investment allowance and levy loss relief, but before the decarbonisation allowance, which the model takes off (firm_epl_decarbonisation_allowance), and before any time apportionment to the part of the year when the levy applies. The day-weighted rate in energy_profits_levy does that apportionment, as a model convention, so for 2022-23 supply the whole year's profits, not only those from 26 May 2022. The investment allowance rate changed within 2022-23 and 2024-25, so a whole-year figure after it is an approximation in those years. Defaults to 0."
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/2022/40/section/1"
