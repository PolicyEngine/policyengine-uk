from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_economic_crime_levy_uk_revenue(Variable):
    value_type = float
    entity = Firm
    label = "UK revenue for the economic crime levy"
    documentation = (
        "The firm's UK revenue (Finance Act 2022 s.57) for the accounting "
        "period that ends in the financial year from 1 April (s.56), put on a "
        "12-month basis by the firm, which applies the proportionate "
        "adjustment of the bands for a period of another length (s.55(3)). "
        "Revenue is turnover plus other amounts recognised as revenue under "
        "generally accepted accounting practice (s.57(7)). A UK resident "
        "leaves out revenue reasonably attributable to its permanent "
        "establishments abroad; a non-resident counts only revenue "
        "attributable to its UK permanent establishment (s.57(2) and (3)). "
        "This is not firm_turnover, which is sales in the model year. One "
        "figure for one legal person: the Act has no group rule. Defaults to "
        "0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2022/3/section/55",
        "https://www.legislation.gov.uk/ukpga/2022/3/section/56",
        "https://www.legislation.gov.uk/ukpga/2022/3/section/57",
    )
