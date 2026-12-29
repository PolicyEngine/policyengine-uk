from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_cfc_apportioned_chargeable_profits(Variable):
    value_type = float
    entity = Firm
    label = "Firm share of controlled foreign companies' chargeable profits"
    documentation = (
        "P% of each controlled foreign company's chargeable profits "
        "apportioned to the company at step 3 of Taxation (International "
        "and Other Provisions) Act 2010 s.371BC(1), summed over the CFC "
        "accounting periods ending in the company's accounting period. "
        "Amount supplied: the gateway tests, exemptions and apportionment "
        "(Part 9A Chapters 3 to 14) are not modelled. Supply it only for a "
        "UK-resident company with a relevant interest of at least 25% "
        "(s.371BD), and after leaving out P% for shares held as trading "
        "assets (s.371BG). These profits are not part of the company's "
        "taxable total profits. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 0
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2010/8/section/371BC",
        "https://www.legislation.gov.uk/ukpga/2010/8/section/371BD",
        "https://www.legislation.gov.uk/ukpga/2010/8/section/371BG",
    )
