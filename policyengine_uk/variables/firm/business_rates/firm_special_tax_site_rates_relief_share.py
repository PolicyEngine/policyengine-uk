from policyengine_uk.model_api import *


class firm_special_tax_site_rates_relief_share(Variable):
    value_type = float
    entity = Firm
    label = "Share of the business rates bill relieved on a special tax site"
    documentation = (
        "Share of the firm's bill after other reliefs that the council "
        "relieves under its freeport or investment zone rates relief: "
        "property newly occupied, or new space, on a designated site, within "
        "the 5 years the relief lasts. The relief is discretionary, so this "
        "is the share actually granted."
    )
    definition_period = YEAR
    hidden_input = True
    unit = "/1"
    default_value = 0
    reference = "https://www.gov.uk/government/publications/freeports-business-rates-relief-local-authority-guidance/freeports-business-rates-relief-local-authority-guidance"
