from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_close_company_transfer_inheritance_tax(Variable):
    value_type = float
    entity = Firm
    label = "Firm inheritance tax on close company transfers"
    documentation = (
        "Amount supplied: inheritance tax chargeable on transfers of value "
        "made by the company as a close company, apportioned to its "
        "participators under Inheritance Tax Act 1984 section 94, for which"
        " the company is primarily liable (section 202(1)(a)). Each "
        "participator's share is taxed by reference to that participator's "
        "own cumulative transfers and nil-rate band, which no firm dataset "
        "holds, so the model applies no rule to this figure. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/1984/51/section/94",
        "https://www.legislation.gov.uk/ukpga/1984/51/section/202",
    )
