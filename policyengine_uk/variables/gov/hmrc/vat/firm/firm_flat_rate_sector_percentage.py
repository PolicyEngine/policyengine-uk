from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_flat_rate_sector_percentage(Variable):
    label = "VAT flat rate sector percentage"
    documentation = (
        "Flat rate percentage for the firm's category of business, as a "
        "share (0.12 for 12%), before the first-year discount. It is the "
        "rate for firm_flat_rate_category where that is supplied, otherwise "
        "for the category PolicyEngine takes from the firm's SIC section "
        "(firm_flat_rate_category_derived_from_sic), otherwise the rate for "
        "any other activity not listed elsewhere (default_sector_rate). A "
        "supplied value overrides all three. Rates are read at 30 April, so "
        "the temporary rates for catering, hotels and pubs show in 2021-22 "
        "(4.5%, 0% and 1%) but not in 2020-21."
    )
    entity = Firm
    definition_period = YEAR
    value_type = float
    unit = "/1"
    reference = (
        "https://www.legislation.gov.uk/uksi/1995/2518/regulation/55K",
        "https://www.gov.uk/hmrc-internal-manuals/vat-flat-rate-scheme/frs7300",
    )

    def formula(firm, period, parameters):
        p = parameters(period).gov.hmrc.vat.flat_rate
        unset = "UNSET"
        supplied = firm("firm_flat_rate_category", period).decode_to_str()
        derived = firm(
            "firm_flat_rate_category_derived_from_sic", period
        ).decode_to_str()
        category = where(supplied == unset, derived, supplied)
        known = category != unset
        # Index the table only with categories it has; UNSET takes the
        # default below.
        rate = p.category_rate[where(known, category, "ANY_OTHER_ACTIVITY")]
        return where(known, rate, p.default_sector_rate)
