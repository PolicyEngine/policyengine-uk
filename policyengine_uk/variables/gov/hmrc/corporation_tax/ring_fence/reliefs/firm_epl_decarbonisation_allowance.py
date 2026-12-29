from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_epl_decarbonisation_allowance(Variable):
    value_type = float
    entity = Firm
    label = "Firm energy profits levy decarbonisation allowance"
    documentation = (
        "Additional expenditure the company is treated as incurring for the "
        "energy profits levy on its decarbonisation spending "
        "(firm_epl_decarbonisation_expenditure): 66% for spending from 1 "
        "November 2024, 80% from 26 May 2022, day-weighted over each financial "
        "year from 1 April as if spending were spread evenly. In 2022-23 the "
        "whole year's spending gets 80%, because the day-weighted levy rate "
        "already apportions the year. It reduces levy "
        "profits, as a deduction in the ring fence trade. Not modelled: the "
        "29% and earlier 80% allowance on other investment expenditure to 31 "
        "October 2024, recycled assets (section 6) and levy losses."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "firm_liable_to_corporation_tax"
    reference = (
        "https://www.legislation.gov.uk/ukpga/2022/40/section/1",
        "https://www.legislation.gov.uk/ukpga/2022/40/section/2",
        "https://www.legislation.gov.uk/ukpga/2025/8/section/16",
    )

    def formula(firm, period, parameters):
        rate = parameters(
            period
        ).gov.hmrc.corporation_tax.ring_fence.reliefs.epl_decarbonisation_allowance_rate
        return rate * max_(firm("firm_epl_decarbonisation_expenditure", period), 0)
