from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_visitor_levy_rate(Variable):
    value_type = float
    entity = Firm
    label = "Scottish council visitor levy rate"
    documentation = (
        "Percentage rate of visitor levy set by the local authority in whose "
        "area the firm provides overnight accommodation, under its visitor levy "
        "scheme (Visitor Levy (Scotland) Act 2024 s6), as a fraction: 0.05 for "
        "5%. Supply the rate in force for the stays in the model year, and 0 "
        "for stays before the council's scheme starts. Rates published by "
        "councils: Edinburgh 5% for stays from 24 July 2026 (first 5 nights); "
        "West Dunbartonshire 5% from 1 July 2027; Glasgow, Aberdeen and "
        "Stirling have schemes from 2027 per VisitScotland. Defaults to 0."
    )
    definition_period = YEAR
    unit = "/1"
    default_value = 0
    hidden_input = True
    reference = (
        "https://www.legislation.gov.uk/asp/2024/8/section/6",
        "https://www.edinburgh.gov.uk/business/visitor-levy-edinburgh",
    )
