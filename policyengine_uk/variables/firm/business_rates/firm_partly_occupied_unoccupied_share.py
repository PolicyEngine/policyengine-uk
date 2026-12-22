from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_partly_occupied_unoccupied_share(Variable):
    value_type = float
    entity = Firm
    label = "Share of rateable value apportioned to the unoccupied part"
    documentation = (
        "Where the council has had the Valuation Office apportion the "
        "rateable value of a partly occupied property between its occupied "
        "and unoccupied parts (LGFA 1988 s.44A, partly occupied property "
        "relief), the share of the rateable value on the unoccupied part. "
        "England only here. The council decides whether to ask for an "
        "apportionment, so set this only where it has. Used with "
        "firm_partly_occupied_months. Default 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = "/1"
    default_value = 0
    reference = "https://www.legislation.gov.uk/ukpga/1988/41/section/44A"
