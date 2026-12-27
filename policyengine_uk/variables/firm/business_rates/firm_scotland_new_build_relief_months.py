from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_scotland_new_build_relief_months(Variable):
    value_type = int
    entity = Firm
    label = "Months of the year in Scottish new-build relief"
    documentation = (
        "Months of the year (0 to 12) in which the firm's Scottish property "
        "gets Business Growth Accelerator new-build relief: from its entry "
        "in the valuation roll until 12 months after it is first occupied, "
        "or four years after the entry if sooner (SSI 2022/49 regs 3 to 8). "
        "Default 0."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 0
    reference = (
        "https://www.legislation.gov.uk/ssi/2022/49/made",
        "https://www.gov.scot/publications/local-government-finance-circular-7-2026-non-domestic-rates-relief-guidance/pages/non-domestic-rates-relief-information-for-scottish-local-authorities/",
    )
