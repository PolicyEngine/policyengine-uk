from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_ipt_higher_rate_premiums(Variable):
    label = "Insurance premiums at the higher rate paid by the firm"
    documentation = (
        "Premiums the firm pays in the year under taxable insurance "
        "contracts charged at the higher rate, net of insurance premium tax "
        "(Finance Act 1994 ss.51 and 51A and Part II of Schedule 6A). "
        "Defaults to 0."
    )
    entity = Firm
    definition_period = YEAR
    uprating = "gov.economic_assumptions.indices.uk_totals.per_capita_gdp"
    hidden_input = True
    value_type = float
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/1994/9/section/51A"
