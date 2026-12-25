from policyengine_uk.model_api import *
from policyengine_uk.utils.rank_members import rank_members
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
        "claimant, or a couple neither of whom is flagged as a parent, anyone "
        "else aged 20 or over in the benefit unit counts too, because the "
        "inference can take a much younger partner for the claimant's child, "
        "or a grandparent for a partner. Beside "
        "such a couple, someone at least 20 years younger than both is taken "
        "for their child and is not charged. Supplying is_claimant_or_partner "
        "settles who counts. "
        "Between equal incomes the person entitled to Child Benefit is charged, "
        "because their partner is charged only for an income that exceeds "
        "theirs, so a tie goes to the one who reports Child Benefit. Where "
        "nobody or both report it, the model takes the elder, and between two "
        "of the same age the head of the family. That is the model's own "
        "choice."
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
            no_parent = ~person.benunit.any(
                can_be_charged & person("is_parent", period)
            )
            # Someone this much younger than both of the couple is presumed to be
            # their child, as is_claimant_or_partner presumes.
            presumed_child = parameters(
                period
            ).household.demographic.benefit_unit.presumed_child
            youngest = person.benunit.min(where(can_be_charged, age, np.inf))
            not_their_child = youngest - age < presumed_child.minimum_age_gap_at_any_age
            can_be_charged = can_be_charged | (
                (one_claimant | (no_parent & not_their_child)) & (age >= age_limit)
            )
        # A unit with no such person: those aged 20 or over, such as where only
        # another household's claimants are supplied, or else anyone, such as a
        # mother of 15 with a baby.
        can_be_charged = can_be_charged | (
            ~person.benunit.any(can_be_charged) & (age >= age_limit)
        )
        can_be_charged = can_be_charged | ~person.benunit.any(can_be_charged)
        # Compare whole pence. Equal incomes made up of different amounts can
        # differ by a fraction of a penny as 32-bit sums.
        income = np.rint(person("adjusted_net_income", period).astype(np.float64) * 100)
        # Section 681B(3)(b) and (4)(c): neither of two equal incomes exceeds
        # the other, so only the person entitled is liable.
        no_award = person("child_benefit_reported", period) <= 0
        rank = rank_members(person, period, can_be_charged, -income, no_award, -age)
        return rank == 0
