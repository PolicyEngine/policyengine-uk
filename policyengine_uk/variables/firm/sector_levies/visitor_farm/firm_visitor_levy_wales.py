from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_visitor_levy_wales(Variable):
    value_type = float
    entity = Firm
    label = "Visitor levy (Wales)"
    documentation = (
        "Visitor levy the firm pays to the Welsh Revenue Authority, for the "
        "principal council, on overnight stays in its visitor accommodation "
        "where the council has introduced the levy (Visitor Accommodation "
        "(Register and Levy) Etc. (Wales) Act 2025 Part 3): £1.30 per person "
        "per night at the higher rate and £0.75 at the lower rate (camping "
        "pitches and shared dormitory rooms) (s32, s33), times the firm's "
        "person-nights at each rate, where firm_visitor_levy_wales_applies. "
        "The rates are set by the Act; whether the council charges the levy "
        "is supplied by the firm (only Cardiff, for stays from 1 April 2027). "
        "Not modelled: a council's additional amount (s34, needs regulations, "
        "none made), exemptions and any limit on nights (applied by the firm to "
        "the nights it supplies), registration and returns."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/asc/2025/5/section/32",
        "https://www.legislation.gov.uk/asc/2025/5/section/33",
        "https://www.gov.wales/check-if-local-council-charges-visitor-levy-wales",
    )

    def formula(firm, period, parameters):
        p = parameters(period).gov.welsh_government.visitor_levy
        higher = max_(firm("firm_visitor_levy_wales_higher_rate_nights", period), 0)
        lower = max_(firm("firm_visitor_levy_wales_lower_rate_nights", period), 0)
        applies = firm("firm_visitor_levy_wales_applies", period)
        return applies * (p.higher_rate * higher + p.lower_rate * lower)
