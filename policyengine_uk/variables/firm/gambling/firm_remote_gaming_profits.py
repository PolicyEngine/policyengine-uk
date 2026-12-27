from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_remote_gaming_profits(Variable):
    value_type = float
    entity = Firm
    label = "Gaming provider's profits on remote gaming"
    documentation = (
        "The gaming provider's profits on remote gaming, such as online "
        "casinos and slots, by chargeable persons, mainly UK persons: "
        "gaming payments less prizes, after losses brought forward (Finance "
        "Act 2014 ss.155 to 158). Leave out gaming exempt under s.161. From "
        "1 April 2027 the treatment of freeplays, prizes and tournaments is "
        "announced to change (Finance Bill 2026-27, not yet law): supply "
        "the profits on the rules in force for the year. A provider outside "
        "the UK is liable too. Only the operator liable for the duty "
        "supplies it. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2014/26/section/155",
        "https://www.legislation.gov.uk/ukpga/2014/26/section/157",
        "https://www.legislation.gov.uk/ukpga/2014/26/section/161",
        "https://www.gov.uk/government/publications/budget-2026-overview-of-tax-legislation-and-rates-ootlar/budget-2026-overview-of-tax-legislation-and-rates-ootlar",
    )
