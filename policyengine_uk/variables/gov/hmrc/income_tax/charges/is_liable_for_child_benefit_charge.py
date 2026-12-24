from policyengine_uk.model_api import *
from policyengine_uk.utils.supplied_inputs import supplied_by


class is_liable_for_child_benefit_charge(Variable):
    value_type = bool
    entity = Person
    label = "Person the High Income Child Benefit Charge falls on"
    documentation = (
        "Whether any High Income Child Benefit Charge for this benefit unit's "
        "Child Benefit falls on this person: the claimant or their partner, "
        "whichever has the higher adjusted net income (ITEPA 2003 s. 681B; "
        "s. 681G defines a partner). A child or young person under 20 is never "
        "charged for the family's Child Benefit, whatever their income, unless "
        "they are its claimant or partner. Where the model infers a single "
        "claimant, anyone else aged 20 or over in the benefit unit counts too, "
        "because the inference can take a much younger partner, entered without "
        "a role, for the claimant's child. Supplying is_claimant_or_partner "
        "settles who counts. "
        "Between equal incomes the law charges the one entitled to Child "
        "Benefit; the model does not hold which of a couple that is, and takes "
        "the elder."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/ukpga/2003/1/section/681B",
        "https://www.legislation.gov.uk/ukpga/2003/1/section/681G",
    )

    def formula(person, period, parameters):
        age_limit = parameters(
            period
        ).gov.hmrc.child_benefit.eligibility.qualifying_young_person_age_limit
        age = person("age", period)
        can_be_charged = person("is_claimant_or_partner", period)
        if not supplied_by(person, "is_claimant_or_partner", period):
            one_claimant = person.benunit.sum(can_be_charged) < 2
            can_be_charged = can_be_charged | (one_claimant & (age >= age_limit))
        # A unit with no such person: those aged 20 or over, such as where only
        # another household's claimants are supplied, or else anyone, such as a
        # mother of 15 with a baby.
        can_be_charged = can_be_charged | (
            ~person.benunit.any(can_be_charged) & (age >= age_limit)
        )
        can_be_charged = can_be_charged | ~person.benunit.any(can_be_charged)
        # In float64, so that a year of age breaks a tie at any income.
        income = person("adjusted_net_income", period).astype(np.float64)
        rank = person.get_rank(
            person.benunit, -income - age * 1e-6, condition=can_be_charged
        )
        return can_be_charged & (rank == 0)
