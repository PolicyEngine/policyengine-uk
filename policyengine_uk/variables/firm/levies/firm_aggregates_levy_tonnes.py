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
        "tonnes. "
        "Material that is not taxable aggregate never belongs here (Finance "
        "Act 2001 ss.17-19): for example aggregate previously used for "
        "construction, aggregate won by navigational dredging, spoil from "
        "china and ball clay extraction, spoil from separating coal, lignite, "
        "slate and listed industrial minerals, aggregate excavated for a "
        "structure or infrastructure, material mainly of coal, lignite, "
        "slate, industrial combustion or smelting by-products, drill "
        "cuttings, or clay, soil and organic matter, stone cut to flat "
        "surfaces, aggregate used to make lime or cement or to extract "
        "industrial minerals, and shale not used for construction (exempt "
        "processes, s.18(2); removal for an exempt process is not commercial "
        "exploitation, s.19(3)(c)), and aggregate returned unmixed to the "
        "land at its originating site, or to a farm or forestry site "
        "(s.19(3)(e), (4A)-(4B)). The relieved tonnage to "
        "take off is, as HMRC's tax relief statistics (January 2026) name "
        "it, aggregate exported, used in an exempt or prescribed industrial "
        "or agricultural process, disposed of to its originating site or to "
        "landfill, or used for beach replenishment. The model has no memo "
        "line for these. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    reference = (
        "https://www.legislation.gov.uk/ukpga/2001/9/section/16",
        "https://www.legislation.gov.uk/asp/2024/14/section/5",
        "https://www.legislation.gov.uk/asp/2024/14/section/15",
        "https://www.legislation.gov.uk/ukpga/2001/9/section/17",
        "https://www.legislation.gov.uk/ukpga/2001/9/section/18",
        "https://www.legislation.gov.uk/ukpga/2001/9/section/19",
        "https://www.gov.uk/government/statistics/tax-reliefs/tax-relief-statistics-january-2026",
    )
