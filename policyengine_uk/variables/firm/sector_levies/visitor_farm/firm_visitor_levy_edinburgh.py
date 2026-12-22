from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_visitor_levy_edinburgh(Variable):
    value_type = float
    entity = Firm
    label = "Visitor levy (Edinburgh)"
    documentation = (
        "City of Edinburgh Council visitor levy the firm pays as the person "
        "liable for paid overnight accommodation in Edinburgh (Visitor Levy "
        "(Scotland) Act 2024 ss3, 5, 8; the council's scheme): 5% of the "
        "accommodation cost before VAT, on the first 5 nights of a stay, for "
        "stays from 24 July 2026, read on the council's own page. The firm "
        "supplies its chargeable accommodation charges within the 5-night cap "
        "(firm_visitor_levy_edinburgh_accommodation_charges); the rate is a "
        "parameter. Rates are read at 30 April, as for every firm rule, so "
        "model year 2026 shows £0 although the levy ran from 24 July 2026. The "
        "rate is carried forward flat (carried forward, not a forecast). Not "
        "modelled: exemptions (applied by the firm to the charges it "
        "supplies), the night cap (supplied within the charges; reference "
        "parameter max_nights) and the timing of returns."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.edinburgh.gov.uk/business/visitor-levy-edinburgh",
        "https://www.legislation.gov.uk/asp/2024/8/section/5",
    )

    def formula(firm, period, parameters):
        p = parameters(period).gov.scottish_government.visitor_levy.edinburgh
        charges = max_(
            firm("firm_visitor_levy_edinburgh_accommodation_charges", period), 0
        )
        return charges * p.rate
