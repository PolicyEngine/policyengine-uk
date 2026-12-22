from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_electric_car_grant_receipt(Variable):
    value_type = float
    entity = Firm
    label = "Electric Car Grant received by the firm as a business buyer"
    documentation = (
        "Electric Car Grant on new zero-emission cars the firm buys or "
        "leases as end customer. DfT (the Office for Zero Emission Vehicles) "
        "pays it from Exchequer funds to the car maker, who passes it in "
        "full to the buyer as a price discount, so it is support to the "
        "buying firm; for the maker it is a pass-through and is not counted. "
        "Formula: band 1 cars (firm_electric_car_grant_band_1_cars) times "
        "gov.dft.electric_car_grant.business_buyer_grant_band_1 (£3,750), "
        "plus band 2 cars times .business_buyer_grant_band_2 (£1,500). "
        "Businesses could be end customers from 16 July 2025 to 16 July "
        "2026 only: from 17 July 2026 the end customer must be a named "
        "individual, so the rule gives 0 from 2027-28. The amounts are "
        "day-weighted over the year from 1 April, which assumes purchases "
        "spread evenly: a firm buying only inside the window gets less than "
        "it received. Not modelled: vehicle eligibility (recommended retail "
        "price up to £37,000; enter eligible cars only). Grant-funded "
        "spending may also reduce the capital allowances the firm can claim "
        "(expenditure met by a public grant); that is not modelled. "
        "Negative inputs count as 0. The receipt is not netted off any tax."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.gov.uk/plug-in-vehicle-grants/cars",
        "https://www.gov.uk/government/publications/plug-in-vehicle-grant-portal-guidance/using-the-electric-car-grant-portal",
    )

    def formula(firm, period, parameters):
        p = parameters(period).gov.dft.electric_car_grant
        band_1 = max_(firm("firm_electric_car_grant_band_1_cars", period), 0)
        band_2 = max_(firm("firm_electric_car_grant_band_2_cars", period), 0)
        return (
            band_1 * p.business_buyer_grant_band_1
            + band_2 * p.business_buyer_grant_band_2
        )
