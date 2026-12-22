from policyengine_uk.model_api import *


class firm_apprenticeship_incentive_receipt(Variable):
    value_type = float
    entity = Firm
    label = "Apprenticeship employer payments received"
    documentation = (
        "Payments the firm received in the year from the Department for "
        "Education for taking on apprentices in England: the hiring payment "
        "(£2,000 from 1 October 2026), the £1,000 payment for young "
        "apprentices, and the foundation apprenticeship payments (£667 at "
        "day 90, £667 at day 242 and £666 on progression). They stack by "
        "design. Formula: each count input times its amount in "
        "gov.dfe.apprenticeship_incentives. Exchequer support: a term of "
        "firm_exchequer_support_received. It is not netted off any tax."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.gov.uk/government/publications/apprenticeship-technical-funding-guide/apprenticeship-technical-funding-guide-from-august-2026"

    def formula(firm, period, parameters):
        p = parameters(period).gov.dfe.apprenticeship_incentives
        f = p.foundation
        return (
            max_(firm("firm_apprenticeship_hiring_payments", period), 0)
            * p.hiring_payment
            + max_(firm("firm_young_apprentice_payments", period), 0)
            * p.young_apprentice_payment
            + max_(firm("firm_foundation_apprentice_day_90_payments", period), 0)
            * f.payment_day_90
            + max_(firm("firm_foundation_apprentice_day_242_payments", period), 0)
            * f.payment_day_242
            + max_(firm("firm_foundation_apprentice_progressions", period), 0)
            * f.progression_payment
        )
