from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_workplace_charging_scheme_receipt(Variable):
    value_type = float
    entity = Firm
    label = "Workplace Charging Scheme grant received by the firm"
    documentation = (
        "Workplace Charging Scheme voucher towards chargepoint sockets at "
        "staff or fleet parking anywhere in the UK, which the Office for "
        "Zero Emission Vehicles (DfT) pays from Exchequer funds. The grant "
        "is paid to the installer and taken off the firm's invoice, so it is "
        "support to the firm. Formula: the lesser of "
        "gov.dft.workplace_charging_scheme.cost_share (75%) times the cost "
        "(firm_workplace_charging_cost) and .cap_per_socket (£350, or £500 "
        "for installations from 1 April 2026) times the sockets installed "
        "(firm_workplace_charging_sockets), counting no more than the "
        "sockets left under the 40-socket lifetime limit "
        "(.max_sockets less firm_workplace_charging_sockets_claimed_before). "
        "The scheme had its final year to 31 March 2027, so the rule gives "
        "0 from 2027-28. Not modelled: the higher caps for state-funded "
        "education, and any subsidy-control limit. Grant-funded spending may "
        "also reduce the capital allowances the firm can claim (expenditure "
        "met by a public grant); that is not modelled. Negative inputs count "
        "as 0. The receipt is not netted off any tax."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.gov.uk/guidance/workplace-charging-scheme-guidance-for-installers",
        "https://www.gov.uk/guidance/changes-to-electric-vehicle-chargepoint-grant-schemes-from-1-april-2026",
    )

    def formula(firm, period, parameters):
        p = parameters(period).gov.dft.workplace_charging_scheme
        cost = max_(firm("firm_workplace_charging_cost", period), 0)
        sockets = max_(firm("firm_workplace_charging_sockets", period), 0)
        before = max_(firm("firm_workplace_charging_sockets_claimed_before", period), 0)
        eligible = min_(sockets, max_(p.max_sockets - before, 0))
        return min_(p.cost_share * cost, p.cap_per_socket * eligible)
