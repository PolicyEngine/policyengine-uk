from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *

BANDS = ("from_4_25t_to_12t", "from_12t_to_18t", "from_18t_to_26t", "over_26t")


class firm_plug_in_truck_grant_receipt(Variable):
    value_type = float
    entity = Firm
    label = "Plug-in truck grant received by the firm"
    documentation = (
        "Plug-in truck grant for new zero-emission trucks, which the Office "
        "for Zero Emission Vehicles (DfT) pays from Exchequer funds through "
        "the dealer or maker, who takes it off the price. Formula: for each "
        "weight band, the number of trucks "
        "(firm_plug_in_truck_grant_trucks_<band>) times the lesser of the "
        "band's cost share times its average upfront cost "
        "(firm_plug_in_truck_grant_price_<band>) and the band's cap under "
        "gov.dft.plug_in_truck_grant.cap (£15,000, £37,000, £52,000 and "
        "£81,000). The cost share is 20% for 4.25 to 12 tonnes and 40% over "
        "12 tonnes, or 30% over 12 tonnes for a large enterprise "
        "(firm_plug_in_truck_grant_large_enterprise) in Northern Ireland "
        "(firm_region). If the firm bought more trucks than "
        ".max_trucks_per_year (100), every band is scaled down in "
        "proportion. Using an average cost is an approximation: where costs "
        "differ around the cap, the sum over single trucks can be lower. "
        "The page is undated, so the rule starts in 2026-27 and later years "
        "carry the rates forward, not a forecast. This rule takes 9 inputs, "
        "above the six-input guide for rule-level builds; it is built on "
        "the lead's instruction. Not modelled: the national limit on grants, "
        "the temporary uplift of January 2026 named only in a press release, "
        "and vehicle eligibility (enter eligible trucks only). Grant-funded "
        "spending may also reduce the capital allowances the firm can claim "
        "(expenditure met by a public grant); that is not modelled. "
        "Negative inputs count as 0. The receipt is not netted off any tax."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.gov.uk/plug-in-vehicle-grants/trucks",
        "https://www.gov.uk/government/publications/plug-in-vehicle-grant-portal-guidance/using-the-plug-in-vehicle-grant-portal",
    )

    def formula(firm, period, parameters):
        p = parameters(period).gov.dft.plug_in_truck_grant
        region = firm("firm_region", period)
        ni_large = (region == region.possible_values.NORTHERN_IRELAND) & firm(
            "firm_plug_in_truck_grant_large_enterprise", period
        )
        heavy_share = where(
            ni_large,
            p.cost_share.over_12t_ni_large_enterprise,
            p.cost_share.over_12t,
        )
        counts = {
            band: max_(firm(f"firm_plug_in_truck_grant_trucks_{band}", period), 0)
            for band in BANDS
        }
        total = sum(counts.values())
        scale = where(
            total > p.max_trucks_per_year,
            p.max_trucks_per_year / max_(total, 1),
            1,
        )
        grant = 0
        for band in BANDS:
            price = max_(firm(f"firm_plug_in_truck_grant_price_{band}", period), 0)
            share = p.cost_share.from_4_25t_to_12t if band == BANDS[0] else heavy_share
            per_truck = min_(share * price, getattr(p.cap, band))
            grant = grant + counts[band] * per_truck
        return scale * grant
