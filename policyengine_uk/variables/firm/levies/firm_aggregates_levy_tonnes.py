from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_aggregates_levy_tonnes(Variable):
    value_type = float
    entity = Firm
    label = "Taxable aggregate tonnes"
    documentation = (
        "Tonnes of taxable aggregate the firm is responsible for subjecting "
        "to commercial exploitation in the year, under the law of the firm's "
        "nation (firm_region): the UK aggregates levy (Finance Act 2001 "
        "s.16) or, from 1 April 2026, Scottish aggregates tax (Aggregates "
        "Tax and Devolved Taxes Administration (Scotland) Act 2024 ss.5-8). "
        "Supply tonnes after the exemptions and, for the UK levy, net of "
        "relieved tonnage (HMRC's taxable tonnage less the tonnage it "
        "reports as relieved) or, for the Scottish tax, net of credited "
        "tonnes. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    reference = (
        "https://www.legislation.gov.uk/ukpga/2001/9/section/16",
        "https://www.legislation.gov.uk/asp/2024/14/section/5",
        "https://www.legislation.gov.uk/asp/2024/14/section/15",
    )
