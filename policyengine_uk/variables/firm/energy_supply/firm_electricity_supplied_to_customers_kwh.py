from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_electricity_supplied_to_customers_kwh(Variable):
    value_type = float
    entity = Firm
    label = "Electricity the firm supplies to customers as a licensed supplier"
    documentation = (
        "For a licensed electricity supplier, kilowatt hours of relevant "
        "electricity it supplied to customers in the year: supply to customers "
        "less electricity excluded from the levies (energy-intensive industries "
        "and, from 2027-28, BICS excluded electricity, which goes in "
        "firm_bics_excluded_electricity_supplied_kwh because the operational "
        "costs levies are still owed on it). All of it is taken to "
        "be supplied in firm_region. It drives the firm_supplier_obligation_ "
        "memo variables, which are never a term of any total, so each pound of "
        "levy is counted once, where it is borne. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = "kWh"
    reference = "https://www.legislation.gov.uk/uksi/2015/1947/article/7"
