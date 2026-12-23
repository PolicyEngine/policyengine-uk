from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_visitor_levy_west_dunbartonshire(Variable):
    value_type = float
    entity = Firm
    label = "Visitor levy (West Dunbartonshire)"
    documentation = (
        "West Dunbartonshire Council visitor levy the firm pays as the person "
        "liable for overnight accommodation in West Dunbartonshire (Visitor "
        "Levy (Scotland) Act 2024 ss3, 5, 8, 12A; the council's scheme): 5% of "
        "total accommodation charges, whole stay, year-round, for stays from 1 "
        "July 2027, less the 1.5% of the levy providers keep (permitted "
        "deduction), both read on the council's own page. The firm supplies "
        "its chargeable accommodation charges "
        "(firm_visitor_levy_west_dunbartonshire_accommodation_charges); the "
        "rate and deduction are parameters. Read at 30 April, the levy first "
        "shows in model year 2028. Carried forward flat (carried forward, not "
        "a forecast). Not modelled: exemptions (applied by the firm to the "
        "charges it supplies) and the timing of returns."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.west-dunbarton.gov.uk/business/visitor-levy/west-dunbartonshire-visitor-levy-scheme",
        "https://www.west-dunbarton.gov.uk/business/visitor-levy/timeline-for-levy",
        "https://www.legislation.gov.uk/asp/2024/8/section/12A",
    )

    def formula(firm, period, parameters):
        p = parameters(period).gov.scottish_government.visitor_levy.west_dunbartonshire
        charges = max_(
            firm("firm_visitor_levy_west_dunbartonshire_accommodation_charges", period),
            0,
        )
        return charges * p.rate * (1 - p.permitted_deduction)
