from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_flat_rate_first_year_share(Variable):
    label = "Share of the year in the first year of VAT registration"
    documentation = (
        "The share of the firm's year, from 0 to 1, in which it is entitled "
        "to the 1-point first-year discount on its flat rate percentage: "
        "from joining the scheme to the day before the first anniversary of "
        "its VAT registration, where it joins within a year of registering "
        "and HMRC learned of its liability to register within a year (reg "
        "55JB). The discount is weighted by this share, which assumes "
        "turnover is spread evenly over the year. Defaults to 0; values "
        "outside 0 to 1 are clipped."
    )
    entity = Firm
    definition_period = YEAR
    hidden_input = True
    value_type = float
    unit = "/1"
    reference = "https://www.legislation.gov.uk/uksi/1995/2518/regulation/55JB"
