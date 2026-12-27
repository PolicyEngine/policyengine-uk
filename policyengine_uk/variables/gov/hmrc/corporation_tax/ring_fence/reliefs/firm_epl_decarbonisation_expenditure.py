from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_epl_decarbonisation_expenditure(Variable):
    value_type = float
    entity = Firm
    label = "Firm energy profits levy decarbonisation expenditure"
    documentation = (
        "The company's capital expenditure in the year on the de-carbonisation "
        "of its upstream petroleum production, incurred for oil-related "
        "activities and not for disqualifying purposes, financing costs or "
        "decommissioning costs: the investment expenditure of section 2 of the "
        "Energy (Oil and Gas) Profits Levy Act 2022. The spend itself is "
        "already deducted in firm_epl_profits through capital allowances; the "
        "model deducts only the additional expenditure the levy treats it as "
        "incurring. Supply only spend whose additional expenditure is not "
        "already deducted in firm_epl_profits. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2022/40/section/2",
        "https://www.legislation.gov.uk/ukpga/2022/40/section/2A",
    )
