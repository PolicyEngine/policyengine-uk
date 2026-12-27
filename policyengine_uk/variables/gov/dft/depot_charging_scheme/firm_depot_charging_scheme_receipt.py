from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_depot_charging_scheme_receipt(Variable):
    value_type = float
    entity = Firm
    label = "Depot Charging Scheme grant received by the firm"
    documentation = (
        "Depot Charging Scheme grant towards chargepoints and civil works at "
        "UK depots for battery-electric vans, HGVs and coaches, which the "
        "Office for Zero Emission Vehicles (DfT) pays from Exchequer funds. "
        "Formula: the lesser of gov.dft.depot_charging_scheme.cost_share "
        "(60%) times the approved eligible cost "
        "(firm_depot_charging_approved_cost, floored at 0) and "
        "gov.dft.depot_charging_scheme.cap (£1 million per organisation). "
        "The 60% rate is published for the window that opened on 11 "
        "November 2026, for projects in 2027-28, so the rule gives 0 before "
        "2027-28; later years carry the 2027-28 rate forward, not a "
        "forecast. Not modelled: approval itself (the window is first come, "
        "first served or competitive, within a £38m budget), one application "
        "per organisation per window, and earlier windows. Grant-funded "
        "spending may also reduce the capital allowances the firm can claim "
        "(expenditure met by a public grant); that is not modelled. The "
        "receipt is not netted off any tax."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.find-government-grants.service.gov.uk/grants/depot-charging-scheme-1"

    def formula(firm, period, parameters):
        p = parameters(period).gov.dft.depot_charging_scheme
        cost = max_(firm("firm_depot_charging_approved_cost", period), 0)
        return min_(p.cost_share * cost, p.cap)
