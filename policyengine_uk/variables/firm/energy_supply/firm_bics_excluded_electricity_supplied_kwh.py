from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_bics_excluded_electricity_supplied_kwh(Variable):
    value_type = float
    entity = Firm
    label = "BICS excluded electricity the firm supplies as a licensed supplier"
    documentation = (
        "For a licensed electricity supplier, kilowatt hours of British "
        "Industrial Competitiveness Scheme excluded electricity it supplied to "
        "customers in the year, from 2027-28. Supply it beside "
        "firm_electricity_supplied_to_customers_kwh, which leaves this "
        "electricity out, and leave out electricity on an EII certificate. The "
        "Renewables Obligation is not owed on it, but the Contracts for "
        "Difference and nuclear regulated asset base operational costs levies "
        "are: regulation 23(2) of each deducts EII excluded electricity only. "
        "It drives firm_supplier_obligation_ memo variables, which are never a "
        "term of any total. Negative values count as 0. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = "kWh"
    reference = (
        "https://www.legislation.gov.uk/uksi/2014/2014/regulation/23",
        "https://www.legislation.gov.uk/uksi/2023/254/regulation/23",
        "https://www.legislation.gov.uk/uksi/2015/1947/article/7",
    )
