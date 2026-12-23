from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_visitor_levy_rate(Variable):
    value_type = float
    entity = Firm
    label = "Scottish council visitor levy rate"
    documentation = (
        "Percentage rate of visitor levy set by a Scottish council whose rate "
        "is not coded (all but Edinburgh and West Dunbartonshire, which have "
        "their own variables), as a fraction: 0.05 for 5%; supplied by the firm "
        "until the council's own page is read. Supply the rate in force for the "
        "stays in the model year, and 0 before the council's scheme starts. "
        "Unconfirmed figures per VisitScotland: Glasgow 5% from 25 January "
        "2027; Aberdeen 7% from 1 April 2027; Stirling 3% (first 7 nights) from "
        "14 June 2027. Defaults to 0."
    )
    definition_period = YEAR
    unit = "/1"
    default_value = 0
    hidden_input = True
    reference = (
        "https://www.legislation.gov.uk/asp/2024/8/section/6",
        "https://www.edinburgh.gov.uk/business/visitor-levy-edinburgh",
    )
