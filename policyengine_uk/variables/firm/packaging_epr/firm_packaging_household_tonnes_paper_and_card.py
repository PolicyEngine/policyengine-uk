from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_packaging_household_tonnes_paper_and_card(Variable):
    label = "Household paper and card packaging the firm supplied (tonnes)"
    documentation = (
        "Tonnes of household packaging of paper and card the firm supplied "
        "as a liable producer in the calendar year before the model year, "
        "the year on which the disposal fee for the assessment year "
        "starting 1 April of the model year is charged (reg 62). Leave out "
        "exempt packaging and offsets. Negative values count as 0. Defaults"
        " to 0."
    )
    entity = Firm
    definition_period = YEAR
    hidden_input = True
    value_type = float
    unit = "tonne"
    reference = "https://www.legislation.gov.uk/uksi/2024/1332/regulation/62"
