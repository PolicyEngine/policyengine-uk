from policyengine_uk.model_api import *


class firm_local_discretionary_rates_relief_share(Variable):
    value_type = float
    entity = Firm
    label = "Share of the business rates bill the council remitted at its discretion"
    documentation = (
        "Share of the firm's bill in England, Wales or Scotland, after every "
        "other relief, that the council took off at its discretion: hardship "
        "relief, local discretionary relief, enterprise zone relief and, in "
        "Scotland, empty property relief. That each Scottish council sets its "
        "own empty property relief has not been confirmed at a source. The "
        "council decides the amount, so this is the share actually granted, "
        "an amount supplied by the firm. Leave out freeport and investment "
        "zone relief (firm_special_tax_site_rates_relief_share). Default 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = "/1"
    default_value = 0
    reference = (
        "https://www.legislation.gov.uk/ukpga/1988/41/section/47",
        "https://www.legislation.gov.uk/ukpga/1988/41/section/49",
        "https://www.legislation.gov.uk/ukpga/1962/9/section/3A",
        "https://www.legislation.gov.uk/ukpga/1962/9/section/4",
        "https://www.legislation.gov.uk/ukpga/1966/51/section/25A",
        "https://www.gov.uk/apply-for-business-rate-relief/hardship-relief",
        "https://www.gov.uk/apply-for-business-rate-relief/enterprise-zones",
    )
