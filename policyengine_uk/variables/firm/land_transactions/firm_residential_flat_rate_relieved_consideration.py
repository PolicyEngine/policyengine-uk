from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_residential_flat_rate_relieved_consideration(Variable):
    value_type = float
    entity = Firm
    label = "Firm consideration on dwellings relieved from the SDLT flat rate"
    documentation = (
        "The part of firm_residential_consideration for dwellings that would "
        "pay the Stamp Duty Land Tax flat rate (more than £500,000 "
        "attributable to one dwelling, bought by a company, a partnership "
        "with a company member or a collective investment scheme) but are "
        "relieved from it, so pay the ordinary rates for non-individuals "
        "instead: a property rental business, property development or "
        "trading, a trade opening the dwelling to the public, a financial "
        "institution's lending business, home reversion plans, homes for "
        "employees or partners, caretaker flats, farmhouses and qualifying "
        "housing co-operatives (Finance Act 2003 Sch 4A paras 5 to 5FA). "
        "These dwellings stay in firm_residential_consideration and are "
        "taxed there; this input only feeds the memo "
        "firm_residential_flat_rate_relief and changes no tax. Stamp Duty "
        "Land Tax only. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2003/14/schedule/4A",
        "https://www.legislation.gov.uk/ukpga/2003/14/schedule/4A/paragraph/5",
    )
