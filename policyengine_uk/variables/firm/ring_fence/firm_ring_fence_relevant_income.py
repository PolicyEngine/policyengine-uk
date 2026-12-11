from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_ring_fence_relevant_income(Variable):
    value_type = float
    entity = Firm
    label = "Firm ring fence relevant income"
    documentation = (
        "The company's production income from the oil fields with investment "
        "allowance, and tariff income for accounting periods beginning on or "
        "after 16 September 2016, so from 2017-18 here. It limits how much "
        "of the allowance is activated in the year, so at the default of 0 none "
        "is. Each field has its own limit in law; the model pools them, which "
        "activates too much where one field's income exceeds its allowance and "
        "another's does not."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2010/4/section/332F",
        "https://www.legislation.gov.uk/uksi/2019/63",
    )
