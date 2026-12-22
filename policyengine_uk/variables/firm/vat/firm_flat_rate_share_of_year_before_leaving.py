from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_flat_rate_share_of_year_before_leaving(Variable):
    label = "Share of the year on the VAT flat rate scheme before leaving"
    documentation = (
        "For a continuing member of the flat rate scheme that ceases to be "
        "eligible in the year (firm_flat_rate_scheme_eligible false), the "
        "share of the year's supplies, from 0 to 1, made before it left: in "
        "law it stays on the scheme to the end of the VAT period containing "
        "its anniversary when its income passes £230,000 (reg 55M(1)(a), "
        "Notice 733 section 12.2(a)), or to the start of the 30 days under "
        "the 30-day test. The liability is this share of the flat rate "
        "liability plus the rest of the normal liability, which assumes "
        "supplies and purchases spread evenly over the year. Defaults to "
        "0, which moves such a firm to normal accounting for the whole "
        "year. Values outside 0 to 1 are clipped."
    )
    entity = Firm
    definition_period = YEAR
    hidden_input = True
    value_type = float
    unit = "/1"
    reference = (
        "https://www.legislation.gov.uk/uksi/1995/2518/regulation/55M",
        "https://www.gov.uk/guidance/flat-rate-scheme-for-small-businesses-vat-notice-733--2",
    )
