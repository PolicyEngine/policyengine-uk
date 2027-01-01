from policyengine_uk.model_api import *


class travel_grant_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Eligible for Travel Grant"
    documentation = (
        "Whether the person is eligible for Student Finance England Travel Grant. "
        "This first-pass model uses explicit placement inputs, the published England coverage rule, "
        "the clinical-placement NHS-bursary exclusion, and a maintenance-loan proxy for income-assessed support."
    )
    definition_period = YEAR
    defined_for = "would_claim_travel_grant"

    def formula(person, period, parameters):
        return qualifies_for_travel_grant(person, period)


def qualifies_for_travel_grant(person, period):
    """Schedule 4 paragraph 10 counts students even if they decline payment.

    Reg 38(4)(a) bars every grant in a year with a means-tested healthcare
    bursary, on a placement abroad too."""
    country = person.household("country", period)
    in_england = country == country.possible_values.ENGLAND
    abroad = person("travel_grant_abroad_placement", period)
    clinical = person("travel_grant_clinical_placement", period) & person(
        "travel_grant_income_assessed_support", period
    )
    bursary = person("travel_grant_receives_means_tested_nhs_bursary", period)
    expenses = person("travel_grant_eligible_expenses", period)
    return in_england & (abroad | clinical) & ~bursary & (expenses > 0)
