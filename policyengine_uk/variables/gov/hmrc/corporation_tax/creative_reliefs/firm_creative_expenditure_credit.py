from policyengine_uk.model_api import *


class firm_creative_expenditure_credit(Variable):
    value_type = float
    entity = Firm
    label = "Firm Audio-Visual and Video Games Expenditure Credit"
    documentation = (
        "Audio-Visual or Video Games Expenditure Credit for the year: the "
        "rate for the production type times qualifying expenditure (CTA 2009 "
        "s.1179CA, s.1179DV, s.1179FN), plus, for a film or high-end "
        "television programme, the visual effects credit (s.1179EC). The "
        "visual effects credit is 39% of UK visual effects expenditure less "
        "34% of the part of it left after the 80% cap; this one-line form is "
        "derived from the steps in s.1179EC(4), and gives visual effects "
        "expenditure 39% in all. The credit is a taxable receipt of the "
        "production trade (s.1179CB). Not modelled: a production that has "
        "claimed at 34% staying at 34% (s.1179DV(4)), visual effects claims "
        "only from the completion period, and the separate production trade."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2009/4/section/1179CA",
        "https://www.legislation.gov.uk/ukpga/2009/4/section/1179DV",
        "https://www.legislation.gov.uk/ukpga/2009/4/section/1179EC",
        "https://www.legislation.gov.uk/ukpga/2009/4/section/1179FN",
    )

    def formula(firm, period, parameters):
        p = parameters(period).gov.hmrc.corporation_tax.creative_reliefs
        relief_type = firm("firm_creative_relief_type", period)
        types = relief_type.possible_values
        qualifying = firm("firm_creative_qualifying_expenditure", period)
        ordinary = p.expenditure_credit.rate[relief_type] * qualifying
        core = max_(firm("firm_creative_core_expenditure", period), 0)
        uk = min_(max_(firm("firm_creative_uk_core_expenditure", period), 0), core)
        vfx = min_(max_(firm("firm_creative_uk_vfx_expenditure", period), 0), uk)
        removed_by_cap = max_(uk - p.uk_expenditure_cap * core, 0)
        v = p.expenditure_credit.visual_effects
        vfx_credit = max_(
            v.rate * vfx - v.ordinary_rate * max_(vfx - removed_by_cap, 0), 0
        )
        has_vfx_credit = (relief_type == types.FILM_OR_HIGH_END_TV) & (ordinary > 0)
        return ordinary + where(has_vfx_credit, vfx_credit, 0)
