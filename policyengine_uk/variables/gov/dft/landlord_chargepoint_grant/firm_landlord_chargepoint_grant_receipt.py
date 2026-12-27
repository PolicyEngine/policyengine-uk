from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_landlord_chargepoint_grant_receipt(Variable):
    value_type = float
    entity = Firm
    label = "Landlord chargepoint grant received by the firm"
    documentation = (
        "Electric vehicle chargepoint grant for residential landlords, for "
        "sockets at let residential property anywhere in the UK, which the "
        "Office for Zero Emission Vehicles (DfT) pays from Exchequer funds. "
        "Landlords must be registered at Companies House, VAT registered or "
        "a registered social housing provider. Formula: the lesser of "
        "gov.dft.landlord_chargepoint_grant.cost_share (75%) times the cost "
        "(firm_landlord_chargepoint_cost) and .cap_per_socket (£350, or £500 "
        "from 1 April 2026) times the sockets installed "
        "(firm_landlord_chargepoint_sockets), counting no more than "
        ".max_sockets_per_year (200). The grant had its final year to 31 "
        "March 2027, so the rule gives 0 from 2027-28. Not modelled: the "
        "200-socket limit shared by a group under common control (supply "
        "the firm's share), and eligibility tests on the property. "
        "Grant-funded spending may also reduce the capital allowances the "
        "firm can claim (expenditure met by a public grant); that is not "
        "modelled. Negative inputs count as 0. The receipt is not netted "
        "off any tax."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.gov.uk/electric-vehicle-chargepoint-grant-landlords",
        "https://www.gov.uk/guidance/changes-to-electric-vehicle-chargepoint-grant-schemes-from-1-april-2026",
    )

    def formula(firm, period, parameters):
        p = parameters(period).gov.dft.landlord_chargepoint_grant
        cost = max_(firm("firm_landlord_chargepoint_cost", period), 0)
        sockets = max_(firm("firm_landlord_chargepoint_sockets", period), 0)
        eligible = min_(sockets, p.max_sockets_per_year)
        return min_(p.cost_share * cost, p.cap_per_socket * eligible)
