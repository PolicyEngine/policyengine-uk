from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *

LAND_USES = (
    "horticulture",
    "dairy_grassland",
    "rotational_crops_and_temporary_grass",
    "permanent_crops_and_grassland",
    "upland_and_specified_land",
)
TAPER = (
    "first_band_hectares",
    "first_band_share",
    "second_band_hectares",
    "second_band_share",
    "upper_share",
)


class firm_wales_organic_maintenance_receipt(Variable):
    value_type = float
    entity = Firm
    label = "Welsh organic maintenance payment received by the firm"
    documentation = (
        "Organic maintenance payment for land kept under organic "
        "certification in Wales (Organic Support under the Basic Payment "
        "Scheme 2026 and the Organic Payment under the Sustainable Farming "
        "Scheme), which the Welsh Government pays from Exchequer funds. "
        "Formula: each land use's hectares "
        "(firm_wales_organic_hectares_<land use>, floored at 0) times its "
        "rate under gov.welsh_government.organic_maintenance.rate, tapered "
        "by area under .taper: the full rate on the first 200 hectares, "
        "half on the next 200 and 10% above 400, with the highest paying "
        "land counted first towards those thresholds. Rates are published "
        "for the 2026 scheme year only: later years carry them forward, not "
        "a forecast, and earlier years give 0 (not modelled). Not modelled: the limit on dairy grassland to "
        "organic dairy livestock units divided by 1.3 per hectare (supply "
        "the eligible area), and organic conversion support, a separate "
        "agreement. The payment is a taxable trading receipt; it is not "
        "netted off any tax."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.gov.wales/maintaining-land-under-organic-certification-2026-html"
    )

    def formula(firm, period, parameters):
        p = parameters(period).gov.welsh_government.organic_maintenance
        rates = {use: p.rate[use] for use in LAND_USES}
        taper = {name: p.taper[name] for name in TAPER}
        total = np.zeros(firm.count)

        def tapered_area(hectares):
            # Area up to `hectares`, each hectare weighted by its band share.
            first = min_(hectares, taper["first_band_hectares"])
            second = clip(
                hectares - taper["first_band_hectares"],
                0,
                taper["second_band_hectares"] - taper["first_band_hectares"],
            )
            upper = max_(hectares - taper["second_band_hectares"], 0)
            return (
                taper["first_band_share"] * first
                + taper["second_band_share"] * second
                + taper["upper_share"] * upper
            )

        counted = np.zeros(firm.count)
        # Highest paying land is counted first towards the thresholds.
        for use in sorted(LAND_USES, key=lambda use: -rates[use]):
            hectares = max_(firm(f"firm_wales_organic_hectares_{use}", period), 0)
            weighted = tapered_area(counted + hectares) - tapered_area(counted)
            total = total + rates[use] * weighted
            counted = counted + hectares
        return total
