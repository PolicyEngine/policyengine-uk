from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_plug_in_van_grant_receipt(Variable):
    value_type = float
    entity = Firm
    label = "Plug-in van grant received by the firm"
    documentation = (
        "Plug-in van grant for new zero-emission vans, which the Office for "
        "Zero Emission Vehicles (DfT) pays from Exchequer funds through the "
        "dealer or maker, who takes it off the price. Formula: for each "
        "weight band, the number of vans times the lesser of "
        "gov.dft.plug_in_van_grant.cost_share (35%) times the band's average "
        "price and the band's cap (£2,500 under 2,500kg, £5,000 from 2,500kg "
        "to 4,250kg). If the firm bought more vans than .max_vans_per_year "
        "(1,500 from 6 January 2026, 1,000 before), both bands are scaled "
        "down in proportion. Using an average price is an approximation: "
        "where prices differ around the cap, the sum over single vans can "
        "be lower. No end date is published, so rates are carried forward, "
        "not a forecast. Not modelled: the limited number of grants "
        "nationally, and vehicle eligibility (enter eligible vans only). "
        "Grant-funded spending may also reduce the capital allowances the "
        "firm can claim (expenditure met by a public grant); that is not "
        "modelled. Negative inputs count as 0. The receipt is not netted "
        "off any tax."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.gov.uk/plug-in-vehicle-grants/vans",
        "https://www.gov.uk/government/publications/plug-in-vehicle-grant-portal-guidance/using-the-plug-in-vehicle-grant-portal",
    )

    def formula(firm, period, parameters):
        p = parameters(period).gov.dft.plug_in_van_grant
        small = max_(firm("firm_plug_in_van_grant_small_vans", period), 0)
        large = max_(firm("firm_plug_in_van_grant_large_vans", period), 0)
        small_price = max_(firm("firm_plug_in_van_grant_small_van_price", period), 0)
        large_price = max_(firm("firm_plug_in_van_grant_large_van_price", period), 0)
        total = small + large
        scale = where(
            total > p.max_vans_per_year,
            p.max_vans_per_year / max_(total, 1),
            1,
        )
        per_small = min_(p.cost_share * small_price, p.cap_small_van)
        per_large = min_(p.cost_share * large_price, p.cap_large_van)
        return scale * (small * per_small + large * per_large)
