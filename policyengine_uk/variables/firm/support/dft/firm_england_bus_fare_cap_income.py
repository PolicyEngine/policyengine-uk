from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_england_bus_fare_cap_income(Variable):
    value_type = float
    entity = Firm
    label = "England bus fare cap payments received by the firm"
    documentation = (
        "Payments the firm receives under the national bus fare cap in "
        "England outside London (£3 to the end of 2026, £2 from 1 January to "
        "31 December 2027), a voluntary DfT scheme paid from Exchequer funds, "
        "directly or through local authorities. This is an amount supplied, "
        "not a computed rule: no payment formula or rate is published. The "
        "payment replaces fare income on the passenger's behalf, so it is "
        "revenue, not support: a term of the firm_public_service_income "
        "memo, not of firm_support_received. It is not netted off any tax. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = (
        "https://www.gov.uk/guidance/3-national-bus-fare-cap",
        "https://www.gov.uk/government/speeches/2-bus-fares-from-january-2027",
    )
