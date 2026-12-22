from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_non_residential_lease_annual_rent(Variable):
    value_type = float
    entity = Firm
    label = "Firm relevant annual rent on new non-residential leases"
    documentation = (
        "The total, over the new non-residential leases the firm takes in "
        "the year, of each lease's relevant rent: its average annual rent "
        "over the term or, where different rents are payable for different "
        "parts of the term and are ascertainable at the effective date, the "
        "average annual rent over the part with the highest rent. Like "
        "firm_non_residential_consideration it is a total, split equally "
        "between firm_n_non_residential_purchases transactions. In Scotland "
        "and Wales, a premium on a lease whose relevant rent reaches "
        "gov.revenue_scotland.lbtt.lease_premium_nil_band_rent_limit or "
        "gov.wra.land_transaction_tax.lease_premium_nil_band_rent_limit loses "
        "the nil rate band. Defaults to 0, which leaves the tax on the "
        "consideration unchanged."
    )
    definition_period = YEAR
    uprating = "gov.economic_assumptions.indices.uk_totals.per_capita_gdp"
    hidden_input = True
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/asp/2013/11/schedule/19/paragraph/9",
        "https://www.legislation.gov.uk/anaw/2017/1/schedule/6/paragraph/36",
    )
