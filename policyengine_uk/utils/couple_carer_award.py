"""Which partner has the carer benefit when a couple care for one person.

The couple elect one of them (SSCBA 1992 s. 70(7ZA)), who alone can also have
the Universal Credit carer element for that person (s. 70(7A)). The data don't
record the election. The model assumes that a couple knows its best choice:
``elect_carer`` works out the couple's taxes and benefits with each partner as
the carer and keeps the larger total.

The inputs often can't show whether the two care for one person or for two
different people, who could each bring a benefit or an element. Then the
couple also have a third position, in which one partner has the benefit and the
other the element (``split_holder``).
"""

from contextlib import contextmanager
from pathlib import Path

import numpy as np

from policyengine_uk.programs import budget_variables_in_effect
from policyengine_uk.utils.household_subset import (
    WHOLE_POPULATION,
    household_subset,
    whole_population_value,
)
from policyengine_uk.utils.stated_heads import stated_heads
from policyengine_uk.utils.supplied_inputs import (
    is_supplied_input,
    stored_supplied_value,
    supplied_input,
)

ELECTION = "is_elected_couple_carer"
SAME_PERSON = "partners_care_for_same_severely_disabled_person"
BENEFIT = "is_entitled_to_carer_benefit"
ELEMENT = "uc_carer_element_included_for_claimant"
# Where the model keeps its own formulas.
VARIABLES = Path(__file__).parents[1] / "variables"


def _supplied_receipt(person, period, receipt_name, amount_name):
    receipt = supplied_input(person, receipt_name, period)
    if receipt is not None:
        return receipt
    amount = supplied_input(person, amount_name, period)
    return np.zeros(person.count, dtype=bool) if amount is None else amount > 0


def _supplied_payment(person, period):
    """Who an input says is paid a carer benefit."""
    receives = supplied_input(person, "receives_carer_benefit", period)
    if receives is not None:
        return receives
    return _supplied_receipt(
        person, period, "receives_carers_allowance", "carers_allowance"
    ) | _supplied_receipt(
        person, period, "receives_carer_support_payment", "carer_support_payment"
    )


def unlimited_carer_benefit_entitlement(person, period, barred_by_education=0):
    """Keep the existing award inference independent of the couple limit.

    Direct inputs remain authoritative; cached formula results are not inputs.
    This mirrors the entitlement reader before the restriction, so the shared
    care-target default does not depend on the awards it now restricts.

    barred_by_education is the Carer Support Payment that education or training
    alone keeps out of each person's candidate amount (SSI 2023/302 reg 13).
    Pass it to read the entitlement as if there were no such bar. It matters
    only where the candidate decides the question. An input that supplies the
    entitlement or a pre-overlap amount decides it instead.
    """
    supplied = supplied_input(person, "is_entitled_to_carer_benefit", period)
    if supplied is not None:
        return supplied
    amounts = []
    for name in ("carers_allowance", "carer_support_payment"):
        amount = supplied_input(person, name + "_pre_overlap", period)
        if amount is None:
            amount = person(name + "_pre_couple_limit", period)
            if name == "carer_support_payment":
                amount = amount + barred_by_education
        amounts.append(amount)
    return (amounts[0] + amounts[1] > 0) | _supplied_payment(person, period)


# The steps from a carer benefit's conditions to who receives it.
CARER_BENEFIT_STEPS = (
    "carers_allowance_pre_couple_limit",
    "carers_allowance_pre_overlap",
    "carers_allowance",
    "carer_support_payment_pre_couple_limit",
    "carer_support_payment_pre_overlap",
    "carer_support_payment",
    "receives_carers_allowance",
    "receives_carer_support_payment",
    "receives_carer_benefit",
    "is_entitled_to_carer_benefit",
)


def only_carers_have_the_benefit(person, period, parameters):
    """Whether everyone with a carer benefit is known to care the qualifying
    hours, or to report an award they would claim: the model's own formulas
    give it to nobody else. An input or a reform's formula could.

    A rule that asks only who is a carer then need not ask who has the benefit.
    That would try a couple's elections for every year such a rule covers, and
    building a simulation asks for the seven years from 2026."""
    gov = parameters(period).gov
    if period.start.year >= 2025:  # when Carer Support Payment starts here
        csp = gov.social_security_scotland.carer_support_payment
        if csp.min_hours < gov.dwp.carers_allowance.min_hours:
            return False
    for name in CARER_BENEFIT_STEPS:
        if supplied_input(person, name, period) is not None:
            return False
        variable = person.simulation.tax_benefit_system.get_variable(name)
        formula = variable.get_formula(period)
        if (
            formula is None
            or VARIABLES not in Path(formula.__code__.co_filename).parents
        ):
            return False
    return True


def provides_qualifying_care(person, period, parameters):
    """Who gives a severely disabled person the qualifying hours of care, or
    reports a Carer's Allowance award they would claim. See
    ``is_carer_for_benefits``."""
    min_hours = parameters(period).gov.dwp.carers_allowance.min_hours
    meets_hours = (person("care_hours", period) >= min_hours) & person(
        "cares_for_severely_disabled_person", period
    )
    # A reported Carer's Allowance award the person would claim is evidence of
    # the caring itself, where no hours are recorded. It still counts when the
    # earnings limit (which the Universal Credit carer element does not apply)
    # stops the allowance being paid. Requiring would_claim is a modelling
    # convention, not the law: regulation 30(2) applies whether or not a claim
    # is made. It keeps an award the person would not claim counting no more
    # than it did before; in the data, would_claim follows reported receipt.
    reports_carers_allowance = (person("carers_allowance_reported", period) > 0) & (
        person("would_claim_carers_allowance", period)
    )
    return meets_hours | reports_carers_allowance


def _couples(person, period):
    """Both partners of each couple who care for the same person."""
    benunit = person.benunit
    partner = person("is_claimant_or_partner", period)
    return partner & (benunit.sum(partner) == 2) & benunit(SAME_PERSON, period)


def _could_have_the_element_alone(person, period, parameters, award):
    """Who cares but could have no carer benefit, in years when the couple can
    elect them for the Universal Credit carer element and so give up the other
    partner's benefit (SSCBA 1992 s. 70(7ZA), (7ZC) and (7A))."""
    carer = parameters(period).gov.dwp.universal_credit.elements.carer
    if not carer.excludes_partner_with_carer_benefit:
        return np.zeros(person.count, dtype=bool)
    cares = supplied_input(person, "is_carer_for_benefits", period)
    if cares is None:
        cares = provides_qualifying_care(person, period, parameters)
    return np.asarray(cares, dtype=bool) & (award <= 0)


def _one_person_unstated(person, period, parameters):
    """Couples who may care for two different people, in years when the rule
    for one person (SSCBA 1992 s. 70(7ZA), (7ZC)) would keep the element from
    the partner of someone with the benefit. ``SAME_PERSON`` is true for them
    only by default."""
    carer = parameters(period).gov.dwp.universal_credit.elements.carer
    if not carer.excludes_partner_with_carer_benefit:
        return np.zeros(person.count, dtype=bool)
    families = person.simulation.populations["benunit"]
    stated = supplied_input(families, SAME_PERSON, period)
    if stated is None:
        return np.ones(person.count, dtype=bool)
    return ~np.asarray(stated, dtype=bool)[families.members_entity_id]


def _pay_before_response(person, period):
    """Pay before any labour supply response or marginal rise, neither of
    which may move a choice between partners. Pay set as an input after the
    simulation was built stands in the simulation itself, and the rises that a
    marginal rate is measured at only in branches of it."""
    simulation = person.simulation
    own_branch = simulation._get_visible_branch_names()[-1]
    entered = stored_supplied_value(
        person.get_holder("employment_income"), period, own_branch
    )
    if entered is not None:
        return entered
    return person("employment_income_before_lsr", period)


def elder_then_less_work(person, period):
    """Keys for ``rank_members`` between partners who may choose which of them
    counts as the carer: the elder, then whoever doesn't earn enough for the
    extended childcare hours without a benefit for caring, then whoever earns
    less, whoever works fewer hours, and a stated head. A modelling choice."""
    earnings = _pay_before_response(person, period) + person(
        "self_employment_income", period
    )
    system = person.simulation.tax_benefit_system
    hours = system.parameters(period).gov.dfe.extended_childcare_entitlement
    enough = person("minimum_wage", period) * hours.minimum_weekly_hours * 13
    # The full English qualification formula reads the carer element itself.
    # Use the child's term, school and residence conditions before election.
    country = person.household("country", period)
    in_england = country == country.possible_values.ENGLAND
    qualifying_child = (
        in_england
        & (person("age", period) < 5)
        & (person("extended_childcare_entitlement_term_share", period) > 0)
        & (person("early_years_term_share_before_school", period) > 0)
        & ~person("is_looked_after_by_local_authority", period)
    ) | person("wales_childcare_offer_qualifying_child", period)
    return (
        -person("age", period),
        person.benunit.any(qualifying_child) & (earnings / 4 >= enough),
        earnings,
        person("hours_worked", period),
        *stated_heads(person, period),
    )


# Branches in which another rule asks about the same couple with one of its own
# results changed: tax without their earnings, say, or Pension Credit without
# their ESA. The couple make no new election for such a question. Any other
# branch, such as the higher pay that a marginal rate is measured at, is a
# position of its own, in which they choose again.
SAME_COUPLE_BRANCHES = frozenset(
    {
        "cps_separate_income",
        "cps_split_income",
        "esa_income_limit",
        "esa_income_pension_credit_bar",
        "marriage_allowance_first_elects",
        "marriage_allowance_second_elects",
        "marriage_allowance_without_election",
        "means_test_adjusted_inputs",
        "pension_credit_capital_rounding",
        "property_allowance_not_used",
        "property_allowance_used",
        "tax_credits_pension_credit_passport",
        "uc_non_dep_pension_credit",
    }
)


def election_already_settled(person, period):
    """The election of the simulation this one was made from, where this one
    only holds some of its households or asks about the same couples (see
    ``SAME_COUPLE_BRANCHES``), and None elsewhere."""
    simulation = person.simulation
    parent = getattr(simulation, "parent_branch", None)
    if parent is None:
        return None
    whole = getattr(simulation, WHOLE_POPULATION, None)
    if whole is not None and whole[0] is parent:
        return whole_population_value(person, ELECTION, period)
    if simulation.branch_name.rstrip("_") in SAME_COUPLE_BRANCHES:
        return parent.populations["person"](ELECTION, period)
    return None


def _candidate_award(person, period, parameters):
    """The carer benefit each person could have if their partner had none,
    before overlapping benefits. An input can give a benefit to someone whom
    education would bar; they stand with the award they would have."""
    # That module reads the taper's, which reads this one.
    from policyengine_uk.utils.carer_support_payment import award_barred_by_education

    award = np.maximum(person("carers_allowance_pre_couple_limit", period), 0)
    award = award + np.maximum(
        person("carer_support_payment_pre_couple_limit", period), 0
    )
    barred = award_barred_by_education(person, period, parameters)
    if not (barred > 0).any():
        return award
    holds = (barred > 0) & unlimited_carer_benefit_entitlement(person, period)
    return award + np.where(holds, barred, 0)


def _entered_facts(person):
    """Every fact entered for each person, one at a time, by variable and
    period. Two people alike in all of them are the same to the model."""
    simulation = person.simulation
    variables = simulation.tax_benefit_system.variables
    visible = simulation._get_visible_branch_names()
    keys = {
        (name, str(period), visible.index(branch)): period
        for name, branch, period in tuple(simulation._user_input_keys)
        if branch in visible
        and name in variables
        and variables[name].entity.is_person
        and not name.endswith("_id")
    }
    for (name, _, place), period in sorted(keys.items(), key=lambda item: item[0]):
        entered = stored_supplied_value(person.get_holder(name), period, visible[place])
        if entered is not None:
            yield np.unique(np.asarray(entered), return_inverse=True)[1]


def _not_stated_as(person, head, period):
    """Whether each person is not the stated ``head``, as a list of one key,
    or no key where nobody states one: the model would then take the first
    listed of two people of one age."""
    flagged = person(head, period)
    if not is_supplied_input(person, head, period, flagged):
        return []
    return [~np.asarray(flagged, dtype=bool)]


def _fixed_order(person, period, reports_award, reported, award, chooses_benefit):
    """What decides between two partners when the choice makes no difference to
    their total, most important first. The order they are listed in never does."""
    yield -award
    yield ~reports_award
    yield ~reported
    not_family_head = _not_stated_as(person, "is_benunit_head", period)
    yield from (chooses_benefit & key for key in not_family_head)
    age, earns_enough, pay, hours, *_ = elder_then_less_work(person, period)
    yield from (age, earns_enough, pay, hours)
    yield from not_family_head
    yield from _not_stated_as(person, "is_household_head", period)
    yield from _entered_facts(person)


def _first_of_each_couple(person, couple, keys):
    """The partner in each couple with the lower value of the first key they
    differ in. ``couple`` marks both partners of each."""
    family = person.benunit.members_entity_id
    rows = np.flatnonzero(couple)
    rows = rows[np.argsort(family[rows], kind="stable")]
    one, other = rows[::2], rows[1::2]
    first = np.ones(len(one), dtype=bool)
    tied = np.ones(len(one), dtype=bool)
    for key in keys:
        if not tied.any():
            break
        key = np.asarray(key)
        first[tied & (key[other] < key[one])] = False
        tied &= key[other] == key[one]
    chosen = np.zeros(person.count, dtype=bool)
    chosen[np.where(first, one, other)] = True
    return chosen


def are_split(person, period):
    """Both partners of each couple whom the election leaves in a split: it is
    true for both of them (see ``split_holder``)."""
    elected = _couples(person, period) & person(ELECTION, period)
    return elected & (person.benunit.sum(elected) == 2)


def split_holder(person, period, parameters, restore_barred=False):
    """Who has the carer benefit in a couple in a split, where the partners may
    care for two different people. The other can then have the element.

    It is the larger award, then a reported one, then the family head's, then
    the elder's. ``restore_barred`` counts an award that education bars (SSI
    2023/302 reg 13) as if it weren't barred."""
    from policyengine_uk.utils.carer_support_payment import award_barred_by_education

    couple = _couples(person, period)
    award = _candidate_award(person, period, parameters)
    if restore_barred:
        barred = award_barred_by_education(person, period, parameters)
        award = np.where(award > 0, award, barred)
    reports_award = couple & (award > 0)
    reports_award &= person("carers_allowance_reported", period) > 0
    keys = _fixed_order(person, period, reports_award, reports_award, award, couple)
    return _first_of_each_couple(person, couple, keys)


def split_elements(person, period, parameters):
    """In a couple in a split, the partner without the benefit, who comes first
    for the LCWRA element if the two are of one age, and anyone who can't have
    the carer element because education passed their benefit to the other."""
    split = are_split(person, period)
    nobody = np.zeros(person.count, dtype=bool)
    if not split.any():
        return nobody, nobody
    from policyengine_uk.utils.carer_support_payment import award_barred_by_education

    other = split & ~split_holder(person, period, parameters)
    barred = award_barred_by_education(person, period, parameters) > 0
    if not (split & barred).any():
        return other, nobody
    before = split_holder(person, period, parameters, restore_barred=True)
    paid_to = split & (person("carer_support_payment_pre_overlap", period) > 0)
    return other, split & barred & before & person.benunit.any(paid_to)


# The results that SAME_COUPLE_BRANCHES set to ask their question.
SET_FOR_THE_SAME_COUPLE = (
    "claimant_or_partner_esa_income",
    "cps_elects_to_split_income",
    "cps_restored_statutory_debit",
    "esa_income",
    "esa_income_eligible",
    "makes_marriage_allowance_election",
    "marriage_allowance_if_income_conditions_met",
    "marriage_allowance_relinquished",
    "pension_credit_assessable_capital",
    "tax_credits_applicable_income",
    "uc_housing_costs_element",
    "uses_property_allowance",
)


@contextmanager
def _keeping_what_the_election_does_not_move(simulation):
    """Keep the trials from making ``simulation`` work its results out twice.

    Core records when each variable was first worked out, in branches too. An
    input set on a branch drops everything worked out since. The trials work
    out nearly every variable, so each of SAME_COUPLE_BRANCHES would drop all
    that followed the election, though it keeps the election itself. So take
    those branches' variables out of the record again. All others stay in it:
    a branch with other pay, say, still makes its own election."""
    before = simulation._get_store_history().copy()
    try:
        yield
    finally:
        history = simulation._get_store_history().copy()
        for records in ("_first_stored", "_first_derived"):
            earlier, now = getattr(before, records), getattr(history, records)
            for name in SET_FOR_THE_SAME_COUPLE:
                now.pop(name, None)
                if name in earlier:
                    now[name] = earlier[name]
        simulation._store_history = history


# Public services that household_benefits counts and no carer benefit moves.
SERVICES = {"nhs_spending", "dfe_education_spending", "dft_subsidy_spending"}
# The taxes in household_tax that can follow a benefit.
TAXES = {
    "capital_gains_tax",
    "income_tax",
    "student_loan_repayments",
    "tv_licence",
}
# Totals this close are equal: 32-bit amounts are good to a fraction of a penny.
PENNY = 0.01


def _total_with(simulation, period, elected, element_alone):
    """Each family's benefits less taxes with the given partners as the carers,
    and who has the benefit and the element, worked out on a branch that is
    then dropped. A household's own amounts, such as its TV licence, count for
    each family in it. Someone in ``element_alone`` can be elected only for a
    carer element that an award of Universal Credit includes, so without one
    there is no such total."""
    name = "carer_election_trial"
    while name in simulation.branches or name in simulation._get_visible_branch_names():
        name += "_"
    branch = simulation.get_branch(name)
    try:
        branch.set_input(ELECTION, period, elected)
        parameters = branch.tax_benefit_system.parameters(period)
        signs = {
            name: 1
            for name in budget_variables_in_effect("benefit", parameters)
            if name not in SERVICES
        }
        for name_of_tax in budget_variables_in_effect("tax", parameters):
            if name_of_tax in TAXES:
                signs[name_of_tax] = -1
        family = branch.populations["benunit"]
        total = np.zeros(family.count)
        for variable, sign in signs.items():
            entity = branch.tax_benefit_system.variables[variable].entity.key
            if entity == "person":
                amount = family.sum(np.float64(family.members(variable, period)))
            elif entity == "benunit":
                amount = np.float64(family(variable, period))
            else:
                amount = np.float64(family.household(variable, period))
            total += sign * amount
        holders = np.array(
            [family.members(name, period) for name in (BENEFIT, ELEMENT)], dtype=bool
        )
        one = (family.sum(elected) == 1)[family.members_entity_id]
        alone = elected & element_alone & one
        if alone.any():
            award = family.members.benunit("universal_credit", period) > 0
            total[family.any(alone & ~(holders[1] & award))] = -np.inf
        return total, holders
    finally:
        del simulation.branches[name]


def _best_position(person, period, first, choosing, may_split, element_alone):
    """The election of each couple in ``choosing`` or ``may_split``: ``first``;
    the other partner instead, where the couple is ``choosing`` and that leaves
    them better off by more than a penny; or both, where the couple
    ``may_split`` and neither election leaves them better off than that.

    Each trial changes one couple in a home, and compares it with the same
    position, so two couples who share a home don't decide for each other. The
    homes are held once for each position, so that one pass works out them all;
    where the simulation can't be copied, each takes a pass of its own."""
    trying = choosing | may_split
    turn = person.get_rank(
        person.household, np.zeros(person.count), condition=trying & first
    )
    turn = np.where(trying, person.benunit.max(turn), -1).astype(int)
    # A couple's swap comes before their split. Each is who moves and which.
    trials = [
        ((turn == n) & kind, split)
        for n in range(turn.max() + 1)
        for kind, split in ((choosing, False), (may_split, True))
    ]
    trials = [(who, split) for who, split in trials if who.any()]
    with (
        _keeping_what_the_election_does_not_move(person.simulation),
        household_subset(
            person.simulation, "carer_election", trying, copies=len(trials) + 1
        ) as homes,
    ):
        simulation = homes.simulation
        first_here, alone = homes.take(first), homes.take(element_alone)
        moves = [(homes.take(who), split) for who, split in trials]
        elections = [first_here] + [
            first_here | who if split else first_here ^ who for who, split in moves
        ]
        if homes.copies == 1:
            results = [
                _total_with(simulation, period, tried, alone) for tried in elections
            ]
        else:
            totals, holders = _total_with(
                simulation,
                period,
                np.concatenate(elections),
                np.tile(alone, len(elections)),
            )
            number = len(elections)
            results = zip(np.split(totals, number), np.split(holders, number, axis=1))
        (total, holders), *others = results
        family = simulation.populations["benunit"].members_entity_id[: len(first_here)]
        size = len(total)
        best = first_here
        for (who, split), tried, (new_total, new_holders) in zip(
            moves, elections[1:], others
        ):
            better = new_total > total + PENNY
            if split:
                # An election that gives the two the same is the same position.
                differ = (new_holders != holders).any(axis=0)
                differ = np.bincount(family, weights=differ, minlength=size) > 0
                better |= differ & (new_total >= total - PENNY)
            change = who & better[family]
            best = np.where(change, tried, best)
            holders = np.where(change, new_holders, holders)
            changed = np.bincount(family, weights=change, minlength=size) > 0
            total = np.where(changed, new_total, total)
        best = homes.expand(best)
    return np.where(trying, best, first)


def elect_carer(person, period, parameters):
    """The partner who counts as the carer in each couple caring for the same
    person: one of the two in each such family, and nobody elsewhere.

    A benefit reported for one of them stays with that partner, unless the
    other's award is larger, as the earnings taper can make it. Otherwise,
    where both could have the carer benefit, or one could and the other could
    have the Universal Credit carer element instead, the couple take the
    election that leaves them more in total (``_total_with``). So do couples
    where neither has the benefit, both care and a child is under 5, because
    the free childcare for working parents can depend on who has the element;
    nothing else does. ``_fixed_order`` decides the rest, and equal totals.

    Where nothing says that both care for one person, one partner may have the
    benefit and the other the element. The couple keep that, with both of them
    marked, unless an election leaves them better off.
    """
    benunit = person.benunit
    couple = _couples(person, period)
    award = _candidate_award(person, period, parameters)
    could_have = couple & (award > 0)
    given = supplied_input(person, "is_entitled_to_carer_benefit", period)
    if given is None:
        given = _supplied_payment(person, period)
    reports_award = could_have & (person("carers_allowance_reported", period) > 0)
    reported = reports_award | (could_have & given)
    both_could = couple & (benunit.sum(could_have) == 2)
    first = _first_of_each_couple(
        person,
        couple,
        _fixed_order(person, period, reports_award, reported, award, both_could),
    )
    one_could = couple & (benunit.sum(could_have) == 1)
    element_alone = one_could & _could_have_the_element_alone(
        person, period, parameters, award
    )
    cares = supplied_input(person, "is_carer_for_benefits", period)
    if cares is None:
        cares = provides_qualifying_care(person, period, parameters)
    neither_could = (
        couple
        & ~benunit.any(could_have)
        & (benunit.sum(couple & cares) == 2)
        & benunit.any(person("age", period) < 5)
    )
    either_could = both_could | (couple & benunit.any(element_alone))
    largest = benunit.max(np.where(couple, award, 0))
    stays = (benunit.sum(reported) == 1) & benunit.any(reported & (award >= largest))
    choosing = (either_could & ~stays) | neither_could
    entitled = unlimited_carer_benefit_entitlement(person, period)
    may_split = (
        couple
        & benunit.any(couple & entitled)
        & (benunit.sum(couple & (cares | entitled)) == 2)
        & _one_person_unstated(person, period, parameters)
    )
    if not (choosing | may_split).any():
        return first
    return _best_position(person, period, first, choosing, may_split, element_alone)


def limit_carer_benefit_to_one_partner(person, period, candidate):
    """``candidate``, a carer benefit each person could have, kept for one of
    two partners who care for the same person.

    Only one of them has the entitlement (SSCBA 1992 s. 70(7ZA)(a)): the one
    the couple elect (``elect_carer``), or the other where that partner has no
    award in any part of the year. If the couple elect someone who could have
    only the Universal Credit carer element, neither has the benefit. In the
    year the earnings taper starts, this runs on each part of the year, and the
    election holds in all of them: a partner whose award starts with the taper
    doesn't leave the weeks before it to the other. In a split
    (``split_holder``) one partner has the benefit too. A family with other than
    two partners, and anyone else in it, keeps every candidate award."""
    benunit = person.benunit
    parameters = person.simulation.tax_benefit_system.parameters
    couple = _couples(person, period)
    could_have = couple & (candidate > 0)
    elected = couple & person(ELECTION, period)
    split = are_split(person, period)
    if split.any():
        elected = np.where(split, split_holder(person, period, parameters), elected)
    other = could_have & ~elected & ~benunit.any(could_have & elected)
    if other.any():
        award = _candidate_award(person, period, parameters)
        alone = _could_have_the_element_alone(person, period, parameters, award)
        other = other & ~benunit.any(elected & ((award > 0) | alone))
    has_it = (could_have & elected) | other
    return np.where(couple & ~has_it, 0, candidate)
