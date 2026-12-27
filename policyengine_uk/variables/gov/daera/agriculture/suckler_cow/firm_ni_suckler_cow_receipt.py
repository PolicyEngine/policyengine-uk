from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_ni_suckler_cow_receipt(Variable):
    value_type = float
    entity = Firm
    label = "Suckler Cow Scheme payments received by the firm"
    documentation = (
        "Northern Ireland's Suckler Cow Scheme. DAERA pays it from Exchequer "
        "funds (the devolved budget). Formula: eligible calving events "
        "(firm_ni_suckler_cow_calving_events, floored at 0) times "
        "gov.daera.agriculture.suckler_cow.rate (£100). The model year reads "
        "the scheme year that starts on 1 April of that year; DAERA pays "
        "after it ends (year 1 from 25 June 2026), in the next fiscal year. "
        "The scheme runs from 1 April 2025 to 31 March 2029, so the rule "
        "gives 0 before 2025 and from 2029. Not modelled: the Northern "
        "Ireland-wide limit of 222,000 calving events a year, with its linear "
        "reduction at farm level, and the age and interval conditions, which "
        "the input already applies. The payment is a taxable trading "
        "receipt; it is not netted off any tax."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.daera-ni.gov.uk/articles/sc-scheme-payments",
        "https://www.daera-ni.gov.uk/articles/sap-payment-schemes",
    )

    def formula(firm, period, parameters):
        rate = parameters(period).gov.daera.agriculture.suckler_cow.rate
        events = max_(firm("firm_ni_suckler_cow_calving_events", period), 0)
        return events * rate
