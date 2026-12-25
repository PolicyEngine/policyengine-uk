from policyengine_uk.model_api import *
from policyengine_uk.utils.entered_couple_probe import is_claimant_or_entered_partner


class receives_tax_credits_in_own_right(Variable):
    value_type = bool
    entity = Person
    label = "Receives tax credits in their own right"
    documentation = (
        "Whether a benefit-unit member other than the claimant and the partner "
        "reports a Child Tax Credit or Working Tax Credit award of their own. "
        "No one is responsible for a qualifying young person with such an "
        "award (Child Tax Credit Regulations 2002 reg. 3(1) Rule 4, Cases D "
        "and F). Case D needs an award for a child the young person is "
        "responsible for, which the model reads from their report. A report "
        "counts while tax credits are in payment "
        "(gov.dwp.tax_credits.active) and no reform neutralises that credit. "
        "It never counts for a person under 16, who cannot claim (Tax Credits "
        "Act 2002 s.3(3)), nor for a claimant or partner, whose report is the "
        "family's own award."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/ukpga/2002/21/section/3",
        "https://www.legislation.gov.uk/uksi/2002/2007/regulation/3",
    )

    def formula(person, period, parameters):
        system = person.simulation.tax_benefit_system
        reports_award = np.zeros(person.count, dtype=bool)
        for credit in ("child_tax_credit", "working_tax_credit"):
            if not system.get_variable(credit).is_neutralized:
                reports_award |= person(f"{credit}_reported", period) > 0
        return (
            parameters(period).gov.dwp.tax_credits.active
            & reports_award
            & ~is_claimant_or_entered_partner(person, period)
            & ~person("is_child_for_child_tax_credit", period)
        )
