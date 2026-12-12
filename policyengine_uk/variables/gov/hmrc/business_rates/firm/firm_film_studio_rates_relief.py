from policyengine_uk.model_api import *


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
        "that gets nothing. Applies where firm_is_film_studio is true, for all "
        "the firm's properties. The clawback where a studio stops being used "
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
        relief = max_(bill - p.maximum_share_of_gross * ceiling_base, 0)
        eligible = (
            firm("firm_is_film_studio", period)
            & firm("firm_rates_in_england", period)
            & p.in_effect
        )
        return where(eligible, relief, 0)
