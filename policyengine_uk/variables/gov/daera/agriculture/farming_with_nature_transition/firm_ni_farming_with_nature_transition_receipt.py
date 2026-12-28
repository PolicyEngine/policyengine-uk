from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *

# Each rate in gov.daera.agriculture.farming_with_nature_transition and the
# input holding the quantity it is paid on.
QUANTITY_BY_RATE = {
    "flower_rich_grass_margin": "firm_ni_fwn_transition_flower_rich_grass_margin_hectares",
    "grass_margin": "firm_ni_fwn_transition_grass_margin_hectares",
    "unharvested_cereal_margin": "firm_ni_fwn_transition_unharvested_cereal_margin_hectares",
    "enhanced_herbal_ley": "firm_ni_fwn_transition_enhanced_herbal_ley_hectares",
    "herbal_ley": "firm_ni_fwn_transition_herbal_ley_hectares",
    "farmland_tree_planting": "firm_ni_fwn_transition_farmland_tree_planting_hectares",
    "tree_planting_management": "firm_ni_fwn_transition_tree_planting_management_hectares",
    "winter_cover_crop": "firm_ni_fwn_transition_winter_cover_crop_hectares",
    "winter_stubble": "firm_ni_fwn_transition_winter_stubble_hectares",
    "riparian_strip_2m": "firm_ni_fwn_transition_riparian_strip_2m_metres",
    "riparian_strip_7m": "firm_ni_fwn_transition_riparian_strip_7m_metres",
    "riparian_strip_7m_management": "firm_ni_fwn_transition_riparian_strip_7m_management_metres",
    "hedgerow_management": "firm_ni_fwn_transition_hedgerow_management_metres",
    "new_hedgerow": "firm_ni_fwn_transition_new_hedgerow_metres",
    "protective_fencing": "firm_ni_fwn_transition_protective_fencing_metres",
    "gates": "firm_ni_fwn_transition_gates",
    "troughs": "firm_ni_fwn_transition_troughs",
    "pasture_pumps": "firm_ni_fwn_transition_pasture_pumps",
}


class firm_ni_farming_with_nature_transition_receipt(Variable):
    value_type = float
    entity = Firm
    label = "Farming with Nature Transition Scheme payments received by the firm"
    documentation = (
        "Northern Ireland's Farming with Nature Transition Scheme. DAERA pays "
        "it from Exchequer funds (the devolved budget). Formula: the sum over "
        "14 actions and 4 supporting items of the quantity completed in the "
        "year (each floored at 0) times its rate, limited to the cap per "
        "applicant. The model year is the scheme year: 2025-26 uses the 2025 "
        "rates and the £9,500 cap, 2026-27 the 2026 rates and the £20,000 "
        "cap, and the payment is 0 from 2027-28 because the scheme ends on 31 "
        "March 2027. The amount belongs to the year the work is done, not the "
        "year the money arrives: the first year's payments began to issue on "
        "23 June 2026. Year 1 work was approved and claimed under the 2025 "
        "rules, so the £9,500 limit is used for 2025-26 although payment came "
        "after the limit rose. Not modelled: the date by which work must be "
        "finished (Year 2 work must be complete by 28 February 2027), minimum "
        "areas and lengths, the 10 hectare limit on herbal leys, the limits "
        "on fencing, and the exclusion of designated land, so the firm enters "
        "only eligible quantities. The other Farming with Nature strands are "
        "the amount supplied firm_ni_farming_with_nature_receipt. Not netted "
        "off any tax. A revenue grant or payment is taxable income and is "
        "already inside the profit the firm supplies "
        "(firm_taxable_trading_profit), so do not add it there again. "
        "Spending met by a public grant does not count for capital allowances "
        "(Capital Allowances Act 2001 s.532(1)), so leave it out of the "
        "spending inputs that firm_capital_allowances is computed from; the "
        "model does not adjust them."
    )
    definition_period = YEAR
    unit = GBP
    reference = [
        "https://www.legislation.gov.uk/nisr/2025/101/made",
        "https://www.legislation.gov.uk/nisr/2026/105/made",
        "https://www.daera-ni.gov.uk/news/minister-muir-announces-start-year-1-payments-under-farming-nature-transition-scheme",
    ]

    def formula(firm, period, parameters):
        p = parameters(period).gov.daera.agriculture.farming_with_nature_transition
        payment = sum(
            max_(firm(quantity, period), 0) * p[rate]
            for rate, quantity in QUANTITY_BY_RATE.items()
        )
        return min_(payment, p.cap)
