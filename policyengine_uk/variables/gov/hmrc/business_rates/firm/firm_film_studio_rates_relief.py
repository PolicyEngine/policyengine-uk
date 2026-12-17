from policyengine_uk.model_api import *
from policyengine_uk.utils.firm_business_rates import (
    bills_after_small_business_reliefs,
    characteristics,
    total_over_properties,
    transitional_bills,
)


class firm_film_studio_rates_relief(Variable):
    value_type = float
    entity = Firm
    label = "Film studios business rates relief of the firm"
    documentation = (
        "Film studios relief in England, 2024-25 to 2033-34: discretionary "
        "relief under LGFA 1988 s.47, refunded to councils. It caps the bill "
        "after all other reliefs, freeport and investment zone relief "
        "included, at 60% of the gross bill (with the Transitional Relief "
        "Supplement in 2026-27, guidance paragraph 12(b)). A studio whose bill is already under "
        "that gets nothing. The ceiling applies to each studio (paragraphs 12 "
        "and 14): for a firm rated property by property, reliefs that are "
        "worked out for the whole firm (charitable, retail, hospitality and "
        "leisure, pubs and freeport or investment zone relief) are spread "
        "over its properties in proportion to each one's bill after the small "
        "business reliefs. The empty property exemption is worked out per "
        "property group but spread the same way, which is approximate where "
        "only some properties are empty. Applies where "
        "firm_is_film_studio is true, for all the firm's properties. The clawback where a studio stops being used "
        "for production is not modelled. The supplement the model carries "
        "into 2027-28 and 2028-29 (not yet law) stays in the bill but not "
        "in the ceiling, so in those years the relief takes it all; a "
        "modelling choice set by includes_transitional_relief_supplement."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.gov.uk/guidance/business-rates-film-studio-relief-local-authority-guidance"

    def formula(firm, period, parameters):
        p = parameters(period).gov.hmrc.business_rates.film_studio
        gross = firm("firm_gross_business_rates", period)
        supplement = firm("firm_transitional_relief_supplement", period)
        bill = max_(
            gross
            + supplement
            - firm("firm_business_rates_reliefs_before_special_tax_site", period)
            - firm("firm_special_tax_site_rates_relief", period),
            0,
        )
        ceiling_base = gross + where(
            p.includes_transitional_relief_supplement, supplement, 0
        )
        firm_relief = max_(bill - p.maximum_share_of_gross * ceiling_base, 0)

        # Each studio has its own ceiling (guidance paragraphs 12 and 14).
        # Reliefs given to the whole firm are spread over its properties in
        # proportion to each one's bill after the small business reliefs.
        facts = characteristics(firm, period)
        schemes = transitional_bills(firm, period, parameters)
        ceiling_bases = schemes.gross + where(
            p.includes_transitional_relief_supplement, schemes.supplement, 0
        )
        weights = bills_after_small_business_reliefs(firm, period, parameters)
        total_weight = total_over_properties(facts, weights)
        scale = np.divide(
            bill,
            total_weight,
            out=np.zeros_like(total_weight, dtype=np.float64),
            where=total_weight > 0,
        )
        property_relief = total_over_properties(
            facts,
            max_(weights * scale - p.maximum_share_of_gross * ceiling_bases, 0),
        )
        relief = where(facts.by_property, property_relief, firm_relief)
        eligible = (
            firm("firm_is_film_studio", period)
            & firm("firm_rates_in_england", period)
            & p.in_effect
        )
        return where(eligible, relief, 0)
