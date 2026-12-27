from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_partly_occupied_months(Variable):
    value_type = int
    entity = Firm
    label = "Months of the year with a partly occupied apportionment"
    documentation = (
        "Months of the year (0 to 12) for which the s.44A apportionment of "
        "firm_partly_occupied_unoccupied_share applies, counted from when "
        "the part became unoccupied. Default 0."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 0
    reference = "https://www.legislation.gov.uk/ukpga/1988/41/section/44A"
