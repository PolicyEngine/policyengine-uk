from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_other_transport_grants_receipt(Variable):
    value_type = float
    entity = Firm
    label = "Other transport grants received"
    documentation = (
        "An amount supplied, not a computed rule: transport grants the firm "
        "received in the year that have no variable of their own. They "
        "include the Bus Services Support Grant and temporary fuel support in "
        "Wales, zero-emission bus grants in Scotland (ScotZEB), Mode Shift "
        "Revenue Support, the Waterborne Freight Grant and the Scottish "
        "Freight Facilities Grant. Enter a grant paid through a council only "
        "where the operator is the grant recipient; payment for running a "
        "contracted service is a sale and goes in firm_public_service_income. "
        "Leave out firm_bsog_receipt, firm_bsog_plus_receipt, "
        "firm_network_support_grant_receipt, firm_smart_receipt (Support for "
        "Maritime Training), firm_depot_charging_scheme_receipt and the "
        "vehicle and chargepoint grants, which have their own variables. Each "
        "award is set case by case, so the firm enters the total it was paid. "
        "Enter a grant once, in the input for its purpose; where two fit, use "
        "the input that names the scheme; if none does, the paying department "
        "decides. Leave out loans, guarantees, share purchases and help in "
        "kind. It is not netted off any tax. A revenue grant or payment is "
        "taxable income and is already inside the profit the firm supplies "
        "(firm_taxable_trading_profit), so do not add it there again. "
        "Spending met by a public grant does not count for capital allowances "
        "(Capital Allowances Act 2001 s.532(1)), so leave it out of the "
        "spending inputs that firm_capital_allowances is computed from; the "
        "model does not adjust them. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.gov.wales/temporary-fuel-cost-support-announced-bus-school-community-transport-wales"
