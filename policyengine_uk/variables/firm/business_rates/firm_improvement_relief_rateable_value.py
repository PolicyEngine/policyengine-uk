from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_improvement_relief_rateable_value(Variable):
    value_type = float
    entity = Firm
    label = "Rateable value ignored under improvement relief"
    documentation = (
        "The part of the firm's rateable value that comes from qualifying "
        "improvement works and is ignored while improvement relief runs: G "
        "in LGFA 1988 Schedule 4ZA paragraph 10, as shown on the Valuation "
        "Office certificate (England and Wales), or the increase in "
        "rateable value from the improvement under Scotland's Business "
        "Growth Accelerator (SSI 2022/49 reg 10). It is part of "
        "firm_rateable_value, which keeps its meaning. Used with "
        "firm_improvement_relief_months. Default 0: no relief."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    default_value = 0
    reference = (
        "https://www.legislation.gov.uk/ukpga/1988/41/schedule/4ZA",
        "https://www.legislation.gov.uk/ssi/2022/49/data.htm",
    )
