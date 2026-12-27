from policyengine_uk.model_api import *


class FirmSpecialTaxSite(Enum):
    NONE = "No special tax site"
    ENGLAND_FREEPORT = "Freeport tax site in England"
    ENGLAND_INVESTMENT_ZONE_IN_FREEPORT = (
        "Investment zone tax site in England connected to a freeport"
    )
    ENGLAND_INVESTMENT_ZONE = "Investment zone tax site in England"
    SCOTLAND_GREEN_FREEPORT = "Green freeport tax site in Scotland"
    SCOTLAND_INVESTMENT_ZONE = "Investment zone tax site in Scotland"
    WALES_FREEPORT = "Freeport tax site in Wales"
    WALES_INVESTMENT_ZONE = "Investment zone tax site in Wales"


class firm_special_tax_site(Variable):
    value_type = Enum
    entity = Firm
    label = "Firm special tax site"
    documentation = (
        "The freeport or investment zone tax site (a special tax site, "
        "Finance Act 2021 s.113) where the firm's relieved plant, buildings, "
        "employees and rated property are. It sets the sunset date and the "
        "rates relief years; the reliefs themselves come from the share and "
        "count inputs, which default to none. A site is connected to a "
        "freeport in England if it lies within one or the Treasury "
        "considered it freeport-related when designating it (SI 2024/574 "
        "reg 2(2)); an investment zone site that is gets the freeport "
        "sunset date, 30 September 2031, and investment zone rates relief. "
        "A firm with several sites uses the one where most of its relieved "
        "activity is. Northern Ireland has no sites."
    )
    definition_period = YEAR
    hidden_input = True
    possible_values = FirmSpecialTaxSite
    default_value = FirmSpecialTaxSite.NONE
    reference = (
        "https://www.legislation.gov.uk/ukpga/2021/26/section/113",
        "https://www.legislation.gov.uk/uksi/2024/574/made",
    )
