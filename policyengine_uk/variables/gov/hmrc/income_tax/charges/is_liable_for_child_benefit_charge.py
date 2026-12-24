from policyengine_uk.model_api import *


class is_liable_for_child_benefit_charge(Variable):
    value_type = bool
    entity = Person
    label = "Person the High Income Child Benefit Charge falls on"
    documentation = (
        "Whether any High Income Child Benefit Charge for this benefit unit's "
        "Child Benefit falls on this person: the claimant or their partner, "
        "whichever has the higher adjusted net income (ITEPA 2003 s. 681B; "
        "s. 681G defines a partner). A child or young person in the family is "
        "never charged, whatever their income. Between equal incomes the law "
        "charges the one entitled to Child Benefit; the model does not hold "
        "which of a couple that is, and takes the elder."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/ukpga/2003/1/section/681B",
        "https://www.legislation.gov.uk/ukpga/2003/1/section/681G",
    )

    def formula(person, period, parameters):
        claimant_or_partner = person("is_claimant_or_partner", period)
        # In float64, so that a year of age breaks a tie at any income.
        income = person("adjusted_net_income", period).astype(np.float64)
        tie_breaker = person("age", period) * 1e-6
        rank = person.get_rank(
            person.benunit,
            -income - tie_breaker,
            condition=claimant_or_partner,
        )
        return claimant_or_partner & (rank == 0)
