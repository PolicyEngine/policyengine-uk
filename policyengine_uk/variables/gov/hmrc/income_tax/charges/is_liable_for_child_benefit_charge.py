from policyengine_uk.model_api import *
from policyengine_uk.utils.child_benefit import charge_payer, separate_recipients
from policyengine_uk.utils.entered_couples import is_entered_as_couple
from policyengine_uk.utils.reform_roles import reform_roles, single_claimant
from policyengine_uk.utils.supplied_inputs import (
    is_supplied_input,
    supplied_by,
    supplied_input,
)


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
        "else aged 20 or over in the benefit unit counts too. Beside a single "
        "claimant, without entered roles or dependency, someone aged 16 to 19 "
        "also counts if less than 16 years younger and not a child or qualifying "
        "young person for Child Benefit. This is because the "
        "inference can take a much younger partner for the claimant's child, "
        "or a grandparent for a partner. Beside "
        "such a couple, someone at least 20 years younger than both is taken "
        "for their child and is not charged. In an entered couple with one "
        "flagged parent and an apparent grandparent, the parent's sole adult "
        "peer also counts, unless they are a dependent child or a child or "
        "qualifying young person for Child Benefit. Anyone aged 16 or over who reports a positive award "
        "counts. An entered SINGLE or a pair confirmed by last year's roles "
        "prevents adding other adults by age. A grandparent reporting the "
        "award rules out adding the parent's peer. A separate recipient "
        "outside a couple reporting its own award pays on their own award. "
        "This family's explicit is_claimant_or_partner roles for the "
        "charge year take precedence over both entries. "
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
        # Where only another family entered roles, recover this family's
        # inferred roles without overriding an explicit false entry.
        can_be_charged, marked = reform_roles(person, period)
        if not marked.all():
            claimant_count = person.benunit.sum(can_be_charged)
            single = single_claimant(person, period)
            infer_more = ~marked & ~single
            # Last year's pair can confirm this year's inferred pair. It
            # cannot supply a missing partner or displace a current report.
            previous = supplied_input(
                person, "is_claimant_or_partner", period.last_year
            )
            if previous is not None:
                confirmed = (claimant_count == 2) & ~person.benunit.any(
                    previous != can_be_charged
                )
                infer_more &= ~confirmed
            report = person("child_benefit_reported", period)
            reporter = (report > 0) & is_supplied_input(
                person, "child_benefit_reported", period, report
            )
            parent = can_be_charged & person("is_parent", period)
            no_parent = ~person.benunit.any(parent)
            # Someone this much younger than both of the couple is presumed to be
            # their child, as is_claimant_or_partner presumes.
            demographic = parameters(period).household.demographic
            presumed_child = demographic.benefit_unit.presumed_child
            youngest = person.benunit.min(where(can_be_charged, age, np.inf))
            not_their_child = youngest - age < presumed_child.minimum_age_gap_at_any_age
            # The eldest head can be a grandparent paired with the one
            # flagged parent. Only an entered couple supports adding a peer.
            couple = person.benunit.project(
                is_entered_as_couple(person.benunit, period)
            )
            adult_age = demographic.hbai.dependent_child.age_limit
            if couple.any():
                parent_age = person.benunit.max(where(parent, age, 0))
                grandparent = can_be_charged & (
                    age - parent_age >= presumed_child.minimum_age_gap_at_any_age
                )
                peer = (
                    ~can_be_charged
                    & (age >= adult_age)
                    & (np.abs(age - parent_age) < presumed_child.minimum_age_gap)
                    & ~person("is_hbai_dependent_child", period)
                    & ~person(
                        "is_child_or_qualifying_young_person_for_child_benefit",
                        period,
                    )
                )
                can_be_charged = can_be_charged | (
                    infer_more
                    & couple
                    & ~no_parent
                    & person.benunit.any(grandparent)
                    & ~person.benunit.any(grandparent & reporter)
                    & (person.benunit.sum(peer) == 1)
                    & peer
                )
            eligible_report = ~marked & (age >= adult_age) & reporter
            can_be_charged = where(
                single & person.benunit.any(eligible_report),
                eligible_report,
                can_be_charged | eligible_report,
            )
            can_be_charged = can_be_charged | (
                infer_more
                & ((claimant_count < 2) | (no_parent & not_their_child))
                & (age >= age_limit)
            )
            if not supplied_by(person, "is_hbai_dependent_child", period):
                # As in household_based_hitc.charge_members, but compare
                # with the sole inferred claimant, not the eldest adult.
                can_be_charged = can_be_charged | (
                    infer_more
                    & (claimant_count == 1)
                    & (age >= adult_age)
                    & (youngest - age < presumed_child.minimum_age_gap)
                    & ~person(
                        "is_child_or_qualifying_young_person_for_child_benefit",
                        period,
                    )
                )
        # With nobody identified, fall back to those aged 20 or over,
        # or else anyone, such as a mother of 15 with a baby.
        can_be_charged = can_be_charged | (
            ~person.benunit.any(can_be_charged) & (age >= age_limit)
        )
        can_be_charged = can_be_charged | ~person.benunit.any(can_be_charged)
        split = separate_recipients(person, period, parameters)
        if split is not None:
            separate, _, pair = split
            members = where(person.benunit.any(separate), pair, can_be_charged)
            return separate | charge_payer(person, period, members)
        return charge_payer(person, period, can_be_charged)
