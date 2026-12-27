from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_ccl_other_kg(Variable):
    value_type = float
    entity = Firm
    label = "Other taxable commodities bearing climate change levy bought by the firm"
    documentation = (
        "Kilograms of any other taxable commodity (coal and lignite, coke and "
        "semi-coke of coal or lignite, and petroleum coke) in taxable supplies "
        "to the firm in the year (Finance Act 2000 Sch. 6 paras. 3 and 42). "
        "Leave out solid fuel used to generate electricity, which bears the "
        "carbon price support rates instead (firm_cps_coal_gj). Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = "kilogram"
    reference = "https://www.legislation.gov.uk/ukpga/2000/17/schedule/6/paragraph/42"
