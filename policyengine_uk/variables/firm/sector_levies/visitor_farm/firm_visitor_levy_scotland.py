from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_visitor_levy_scotland(Variable):
    value_type = float
    entity = Firm
    label = "Visitor levy (Scotland)"
    documentation = (
        "Visitor levy the firm pays to a Scottish local authority as the person "
        "liable for chargeable transactions for overnight accommodation in the "
        "authority's area (Visitor Levy (Scotland) Act 2024 ss3, 5, 8): the "
        "accommodation charges liable to the levy "
        "(firm_visitor_levy_scotland_accommodation_charges) times the council's "
        "percentage rate (firm_visitor_levy_rate), less any permitted deduction "
        "the scheme lets the provider keep (s12A; "
        "firm_visitor_levy_scotland_deduction_rate). The rate is set by each "
        "council, so it is supplied by the firm; not a computed rule. Councils "
        "with schemes: Edinburgh 5% on the first 5 nights for stays from 24 "
        "July 2026; West Dunbartonshire (1 July 2027, providers keep 1.5%); "
        "Glasgow (25 January 2027), Aberdeen (1 April 2027) and Stirling (14 "
        "June 2027) per VisitScotland. The firm supplies nothing before its council's "
        "start date. Not modelled: fixed-amount schemes (s6A, per room per "
        "night, none adopted), exemptions and rebates (applied by the firm to "
        "the charges it supplies), and the timing of returns. The levy is "
        "usually added to the guest's bill; this variable is the amount the "
        "provider pays over."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/asp/2024/8/section/5",
        "https://www.legislation.gov.uk/asp/2024/8/section/6",
        "https://www.legislation.gov.uk/asp/2024/8/section/12A",
    )

    def formula(firm, period, parameters):
        charges = max_(
            firm("firm_visitor_levy_scotland_accommodation_charges", period), 0
        )
        rate = max_(firm("firm_visitor_levy_rate", period), 0)
        deduction = clip(
            firm("firm_visitor_levy_scotland_deduction_rate", period), 0, 1
        )
        return charges * rate * (1 - deduction)
