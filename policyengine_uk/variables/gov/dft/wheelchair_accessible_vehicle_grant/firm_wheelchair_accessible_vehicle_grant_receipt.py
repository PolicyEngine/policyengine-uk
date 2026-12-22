from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_wheelchair_accessible_vehicle_grant_receipt(Variable):
    value_type = float
    entity = Firm
    label = "Wheelchair accessible vehicle grant received by the firm"
    documentation = (
        "Plug-in grant for new zero-emission wheelchair accessible vehicles, "
        "which the Office for Zero Emission Vehicles (DfT) pays from "
        "Exchequer funds through the dealer or maker, who takes it off the "
        "price. Formula: the number of vehicles "
        "(firm_wheelchair_accessible_vehicle_grant_vehicles) times the "
        "lesser of gov.dft.wheelchair_accessible_vehicle_grant.cost_share "
        "(35%) times the average price "
        "(firm_wheelchair_accessible_vehicle_grant_price) and .cap (£2,500), "
        "if the average price is below .max_rrp (£50,000), else 0. Using an "
        "average price is an approximation. The page is undated, so the "
        "rule starts in 2026-27 and later years carry the rates forward, "
        "not a forecast. Not modelled: the limits of 20 orders per customer "
        "and 200 grants nationally a year, and the zero-emission range test "
        "(enter eligible vehicles only). The taxi part of the plug-in "
        "grants has closed and is not modelled. Grant-funded spending may "
        "also reduce the capital allowances the firm can claim (expenditure "
        "met by a public grant); that is not modelled. Negative inputs count "
        "as 0. The receipt is not netted off any tax."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.gov.uk/plug-in-vehicle-grants/wheelchair-accessible-vehicles"
    )

    def formula(firm, period, parameters):
        p = parameters(period).gov.dft.wheelchair_accessible_vehicle_grant
        vehicles = max_(
            firm("firm_wheelchair_accessible_vehicle_grant_vehicles", period), 0
        )
        price = max_(firm("firm_wheelchair_accessible_vehicle_grant_price", period), 0)
        per_vehicle = min_(p.cost_share * price, p.cap)
        return where(price < p.max_rrp, vehicles * per_vehicle, 0)
