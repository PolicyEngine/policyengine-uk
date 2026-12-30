from policyengine_uk.model_api import *


def match_paid_carers(person, period, left_out=None, carer_element_counts=True):
    """The people whom the household's paid carers care for, as the variable below
    says. ``left_out`` are given no carer: a couple's hospital patient, whose
    stopped carer benefit a scheme already counts as paid.
    ``carer_element_counts`` is false for a scheme that doesn't yet list
    Universal Credit's carer element."""
    claimant_or_partner = person("is_claimant_or_partner", period)
    could_be_cared_for = person("is_severely_disabled_for_carers_allowance", period)
    if left_out is not None:
        could_be_cared_for = could_be_cared_for & ~left_out
    receives = person("receives_carer_benefit", period)
    # An award of Universal Credit which includes the carer element counts
    # as a carer too. A partner's carer element adds no second carer for
    # a couple caring for the same person where one of them receives a
    # carer benefit: they have one relevant entitlement between them
    # (SSCBA 1992 s.70(7ZA) and (7A)).
    same_person = person.benunit(
        "partners_care_for_same_severely_disabled_person", period
    )
    partner_receives = person.benunit.any(claimant_or_partner & receives)
    carer_element = person("has_uc_award_with_carer_element", period) & ~(
        same_person & partner_receives
    )
    carer = receives | (carer_element & carer_element_counts)
    age = person("age", period)
    # Who takes a carer when not everyone can: someone who is not a carer
    # themselves, then person order (get_rank breaks ties by position).
    priority = carer.astype(int)

    # Within the benefit unit: claimants and partners, then other members.
    cp_target = claimant_or_partner & could_be_cared_for
    cp_targets = person.benunit.sum(cp_target)
    targets = person.benunit.sum(could_be_cared_for)
    can_care_for_cp = carer & (cp_targets - cp_target > 0)
    can_care_within = carer & (targets - could_be_cared_for > 0)
    cp_cared_for_within = min_(cp_targets, person.benunit.sum(can_care_for_cp))
    cared_for_within = min_(targets, person.benunit.sum(can_care_within))
    cp_within = cp_target & (
        person.get_rank(person.benunit, priority, condition=cp_target)
        < cp_cared_for_within
    )
    other_target = could_be_cared_for & ~claimant_or_partner
    other_within = other_target & (
        person.get_rank(person.benunit, priority, condition=other_target)
        < cared_for_within - cp_cared_for_within
    )

    # Every carer not placed in their own unit cares for a claimant or
    # partner of another unit. Units take them in descending order of
    # their eldest member's age, each taking as many as it needs from the
    # carers of other units that are not yet placed.
    left_over = person.benunit.sum(carer) - cared_for_within
    eldest = person.get_rank(person.benunit, -age) == 0
    left_over_in_household = person.household.sum(where(eldest, left_over, 0))
    needed = cp_targets - cp_cared_for_within
    order = -age
    if left_out is not None:
        # A couple who already had a carer comes after somebody of the same age:
        # half a day of age decides.
        order = order + 0.5 / 365 * person.benunit.any(left_out)
    unit_order = person.benunit.max(
        where(eldest, person.get_rank(person.household, order, condition=eldest), -1)
    )
    from_other_units = np.zeros_like(needed)
    placed_in_household = np.zeros_like(needed)
    for rank in range(int(np.max(unit_order, initial=-1)) + 1):
        available = max_(
            0,
            min_(
                left_over_in_household - left_over,
                left_over_in_household - placed_in_household,
            ),
        )
        taken = where(unit_order == rank, min_(needed, available), 0)
        from_other_units = from_other_units + taken
        placed_in_household = placed_in_household + person.household.sum(
            where(eldest, taken, 0)
        )
    cp_not_yet = cp_target & ~cp_within
    cp_from_other_units = cp_not_yet & (
        person.get_rank(person.benunit, priority, condition=cp_not_yet)
        < from_other_units
    )
    return cp_within | other_within | cp_from_other_units


class is_cared_for_by_carer_benefit_recipient(Variable):
    value_type = bool
    entity = Person
    label = "Someone receives a carer benefit for caring for this person"
    documentation = (
        "Someone is entitled to and in receipt of Carer's Allowance or Carer "
        "Support Payment, or has an award of Universal Credit which includes "
        "the carer element, in respect of caring for this person: the carer "
        "condition of the legacy severe disability premium (HB Regs 2006 Sch 3 "
        "para 14(2)(a)(iii) and (2)(b); IS, ESA and JSA alike) and of the "
        "Pension Credit severe disability addition (SPC Regs 2002 Sch I para "
        "1(1) and (4)). The data say who receives a carer benefit but not whom "
        "they care for, so the model attributes each award. DWP and Social "
        "Security Scotland pay a carer benefit or carer element for caring "
        "for a person severely disabled for Carer's Allowance "
        "(is_severely_disabled_for_carers_allowance; UC Regs 2013 reg 30), a "
        "carer has one award (SSCBA 1992 s.70(7)), and only "
        "one person has an allowance or a carer element for caring for the "
        "same severely disabled person (s.70(7ZA) to (7ZC) and (7A); before "
        "16 November 2023, s.70(7) contained both rules). The model makes no "
        "one their own carer. A "
        "carer cares for someone in their own benefit unit if they can: a "
        "claimant or partner first, then another member such as a disabled "
        "child. Every other carer in the household, including one left over "
        "in their own unit, cares for a claimant or partner not yet cared for "
        "in another benefit unit if there is one, taking the units in "
        "descending order of their eldest member's age (ties in person order, "
        "the order people are listed in the input or dataset); otherwise the "
        "award is taken to be for someone outside the household. The data "
        "cannot say whether a carer cares for a claimant or partner or for "
        "another disabled member, such as a child, so putting claimants and "
        "partners first, and placing left-over carers only with claimants and "
        "partners of other units, is a choice: where the carer in fact cares "
        "for the child and the claimant or partner otherwise qualifies, it "
        "withholds a premium or addition the law would pay, or for a couple "
        "pays the single rate instead of the double rate. Where not "
        "everyone can have a carer, those who are not carers themselves come "
        "first, then person order; the number cared for in a benefit unit "
        "does not depend on that choice. The model does not observe carers "
        "outside the household, nor a carer whose allowance runs on for up to "
        "eight weeks after the person they cared for has died (s.70(1A)). The "
        "model reads receipt from receives_carer_benefit: a positive Carer's "
        "Allowance or Carer "
        "Support Payment after the overlapping-benefit adjustment. A carer "
        "whose allowance an overlapping benefit, such as a higher State "
        "Pension, reduces to nil keeps the entitlement but receives nothing, "
        "so the model does not attribute the allowance. "
        "has_uc_award_with_carer_element gives "
        "a carer element award from the family's award before the benefit "
        "cap: a carer whose award comes to nil, whether income tapers it to "
        "nil or the family takes Tax-Free Childcare instead, has no award "
        "(Welfare Reform Act 2012 s.5(1)(b); UC Regs 2013 reg 17), and the "
        "model attributes none. The model applies the same attribution in "
        "Northern Ireland (SPC Regs (NI) 2003 Sch 1 para 1(1) and (4), as SR "
        "2016/236 reg 31(7) amended it; HB Regs (NI) 2006 Sch 4 para 14(2); "
        "SR 2016/236 regs 26, 28, 35 and 36 insert the same words in Northern "
        "Ireland's Income Support, Jobseeker's Allowance, pension-age Housing "
        "Benefit and ESA schemes). A carer with both an allowance and a "
        "carer element "
        "counts once. Partners who care for the same severely disabled person "
        "(partners_care_for_same_severely_disabled_person) have one relevant "
        "entitlement between them (s.70(7ZA) and (7A)), so where one of them "
        "receives a carer benefit, the other's carer element adds no second "
        "carer."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/ukpga/1992/4/section/70",
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/3/paragraph/14",
        "https://www.legislation.gov.uk/uksi/2002/1792/schedule/I/paragraph/1",
        "https://www.legislation.gov.uk/uksi/1987/1967/schedule/2/paragraph/13",
        "https://www.legislation.gov.uk/uksi/2008/794/schedule/4/paragraph/6",
        "https://www.legislation.gov.uk/uksi/1996/207/schedule/1/paragraph/15",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/29",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/30",
        "https://www.legislation.gov.uk/ukpga/2012/5/section/5",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/17",
        "https://www.legislation.gov.uk/nisr/2003/28/schedule/1/paragraph/1",
        "https://www.legislation.gov.uk/nisr/2016/236/regulation/31",
        "https://www.legislation.gov.uk/nisr/2006/405/schedule/4/paragraph/14",
        "https://www.legislation.gov.uk/nisr/2016/216/regulation/30",
        "https://www.legislation.gov.uk/nisi/2015/2006/article/10",
        "https://www.legislation.gov.uk/nisr/2016/216/regulation/17",
    )

    def formula(person, period, parameters):
        return match_paid_carers(person, period)
