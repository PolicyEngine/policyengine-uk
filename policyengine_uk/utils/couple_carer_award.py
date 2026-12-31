"""Couple-only carer award selection, without reading its own final awards."""

from contextvars import ContextVar

import numpy as np

from policyengine_uk.utils.benefit_unit import HALF_PENNY
from policyengine_uk.utils.childcare import working_parent_term_hours
from policyengine_uk.utils.household_subset import household_subset
from policyengine_uk.utils.rank_members import rank_members
from policyengine_uk.utils.stated_heads import stated_heads
from policyengine_uk.utils.uc_lcwra import assessed_lcwra
from policyengine_uk.utils.supplied_inputs import (
    stored_supplied_value,
    supplied_input,
)
from policyengine_uk.variables.gov.dwp.universal_credit.carer_element.has_uc_award_with_carer_element import (
    award_reads_no_other_variable,
)


def _supplied_receipt(person, period, receipt_name, amount_name):
    receipt = supplied_input(person, receipt_name, period)
    if receipt is not None:
        return receipt
    amount = supplied_input(person, amount_name, period)
    return np.zeros(person.count, dtype=bool) if amount is None else amount > 0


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
    receives = supplied_input(person, "receives_carer_benefit", period)
    if receives is None:
        receives = _supplied_receipt(
            person, period, "receives_carers_allowance", "carers_allowance"
        ) | _supplied_receipt(
            person, period, "receives_carer_support_payment", "carer_support_payment"
        )
    return (amounts[0] + amounts[1] > 0) | receives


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
    parameters = system.parameters
    hours = parameters(period).gov.dfe.extended_childcare_entitlement
    enough = person("minimum_wage", period) * hours.minimum_weekly_hours * 13
    # The full English qualification formula reads the carer element itself.
    # Use the child's term, school and residence conditions before election.
    # The parents' income decides some terms of 2020-21, and it includes the
    # carer benefit, so the child's age alone decides here.
    terms = supplied_input(person, "extended_childcare_entitlement_term_share", period)
    if terms is None:
        terms = sum(
            working_parent_term_hours(person, period, parameters, family_income=False)
        )
    country = person.household("country", period)
    in_england = country == country.possible_values.ENGLAND
    qualifying_child = (
        in_england
        & (person("age", period) < 5)
        & (terms > 0)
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


# Some means tests rebuild simulations without the parent branch chain.
# Keep the trial local to this calculation even across those copies.
_TRIAL_ELECTION = ContextVar("trial_carer_election", default=None)


_EARNINGS = {
    "employment_income",
    "self_employment_income",
    "statutory_sick_pay",
    "statutory_maternity_pay_received",
    "statutory_paternity_pay_received",
}


def _remember_paid_carers(trial, period, paid, award, kept):
    """Keep only positive decisions that survive the tax counterfactuals.

    With no earnings there is no tax deduction from UC earnings to change.
    Without childcare costs there is no top-up to take instead. Even removing
    all housing costs in the non-dependant calculation must leave UC payable
    (the work allowance cannot fall). Allow a pound for float arithmetic.
    """
    if not paid.any():
        return
    eligible = paid & (award > trial.benunit("uc_housing_costs_element", period) + 1)
    for name in (
        *sorted(_EARNINGS),
        "miscellaneous_income",
        "uc_company_self_employed_earnings",
        "childcare_expenses",
        "tax_free_childcare_without_universal_credit",
    ):
        eligible &= ~trial.household.any(trial(name, period) != 0)
    eligible &= trial.benunit("uc_earned_income_before_work_allowance", period) == 0
    kept.update(np.asarray(trial.ids)[eligible])


def _paid_carers(person, period):
    # A single calculate call fixes the people, care, disability and rules.
    # Only the tax comparisons, their household subsets and the zero-housing
    # comparison may read the root trial. Other branches decide independently.
    simulation = person.simulation
    trials = getattr(simulation, "carer_trials", None)
    if not trials:
        return None
    known = trials.get((simulation.tax_benefit_system, period))
    if not known:
        return None
    names = simulation._get_visible_branch_names()
    allowed = {
        "marriage_allowance_cases",
        "marriage_allowance_first_elects",
        "marriage_allowance_second_elects",
        "marriage_allowance_without_election",
        "electing_households",
        "means_test_adjusted_inputs",
        "uc_non_dep_pension_credit",
    }
    if any(name.rstrip("_") not in allowed for name in names[:-1]):
        return None
    # The means tests can replace more than wages. Capital income and the
    # Scottish supplements are outside UC unearned income (reg 66). A change
    # to any other source, such as an ESA report, needs its own trial.
    changed = simulation.branch_input_names(names[:-1])
    ignored = {
        "uc_housing_costs_element",
        "carers_allowance_supplement",
        "scottish_carer_supplement",
        "savings_interest_income",
        "dividend_income",
        "property_income",
        "other_investment_income",
        "income_tax_charges",
        "benefits_in_kind",
    }
    if changed - _EARNINGS - ignored:
        return None
    paid = np.isin(person.ids, list(known))
    for name in sorted(changed & _EARNINGS):
        paid &= ~person.household.any(person(name, period) != 0)
    return paid


def _uc_under_election(person, period, families, moves):
    """Two results with the carer benefit moved to the partner without limited
    capability (moves) or left where it is: whether that person has a paid UC
    award with the carer element, and their family's award.

    The trial and its descendants make the election unconditionally. Only
    the parent compares. A carer-element award is cap exempt and
    deductions leave a penny. An LCWRA award is cap exempt too, so the award
    before the cap serves for both. The existing award reader also respects
    supplied UC and avoids the cycle through tax credits and Pension Credit.
    """
    with household_subset(person.simulation, "carer_election", families) as households:
        simulation = households.simulation
        name = "uc_with_non_limited_carer" if moves else "uc_with_limited_carer"
        while (
            name in simulation.branches
            or name in simulation._get_visible_branch_names()
        ):
            name += "_"
        branch = simulation.get_branch(name)
        token = _TRIAL_ELECTION.set(moves)
        try:
            trial = branch.populations["person"]
            paid = trial("has_uc_award_with_carer_element", period)
            if award_reads_no_other_variable(branch, period):
                # The election moves no award that is entered or switched off.
                award = np.zeros(trial.count)
            else:
                award = np.maximum(
                    trial.benunit("universal_credit_pre_benefit_cap", period), 0
                )
                source = person.simulation
                trials = getattr(source, "carer_trials", None)
                if moves and trials is not None and source.branch_name == "default":
                    key = (source.tax_benefit_system, period)
                    _remember_paid_carers(
                        trial,
                        period,
                        paid & households.take(families),
                        award,
                        trials.setdefault(key, set()),
                    )
            return households.expand(paid), households.expand(award)
        finally:
            _TRIAL_ELECTION.reset(token)
            simulation.branches.pop(name, None)


def _moves_to_non_limited_carer(person, period, mixed, able, selected, payment):
    """Families that elect the partner without limited capability: those whose
    paid UC then has the carer element, unless they lose more of the carer
    benefit than they gain in UC."""
    trial = _TRIAL_ELECTION.get()
    if trial is not None:
        return mixed & trial
    benunit = person.benunit
    loss = benunit.max(selected * payment) - benunit.max(able * payment)
    paid = _paid_carers(person, period)
    reuse = np.zeros_like(mixed)
    if paid is not None:
        reuse = mixed & benunit.any(able & paid) & (loss < HALF_PENNY)
        mixed = mixed & ~reuse
        if not mixed.any():
            return reuse
    paid, moved = _uc_under_election(person, period, mixed, moves=True)
    moves = mixed & benunit.any(able & paid)
    loses = moves & (loss >= HALF_PENNY)
    if loses.any():
        _, left = _uc_under_election(person, period, loses, moves=False)
        moves = moves & ~(loses & (moved - left - loss < HALF_PENNY))
    return moves | reuse


def limit_carer_benefit_to_one_partner(person, period, candidate, annual=None):
    """One candidate award for a same-target couple, before overlap reductions.

    The couple jointly elect which of them has the entitlement (SSCBA 1992
    s.70(7ZA)(a)). The data don't record the election, so the model takes the
    one that gives the larger award, as it does for other elections it models.
    The model's own awards differ only under the Carer's Allowance earnings
    taper, though supplied awards can differ in any year. In the year the
    taper starts, the restriction runs on each part of the year, and annual,
    each person's award over the whole year, decides between equal awards in
    a part, so a partner with the award all year keeps it in weeks where the
    other's award equals theirs. Where the awards are still equal, prefer an
    eligible reported recipient. For paid UC, prefer a partner without limited
    capability for work and work-related activity. That element would take the
    place of the carer element, which only the one with the entitlement can have
    (s.70(7ZA) and (7A)). They stay with the other partner where overlapping
    benefits would cost them more of the carer benefit than UC gains. A stated family head comes before age unless
    only that partner meets the earnings test for a qualifying child. Before
    comparing pay, prefer an award not cancelled by overlapping benefits. Other
    members and units with other than two claimant/partner flags are outside
    this couple-only restriction.
    """
    benunit = person.benunit
    partner = person("is_claimant_or_partner", period)
    largest = benunit.max(np.where(partner, candidate, 0))
    eligible = partner & (candidate > 0) & (candidate >= largest)
    if annual is not None:
        largest_annual = benunit.max(np.where(eligible, annual, 0))
        eligible = eligible & (annual >= largest_annual)
    reported = eligible & (person("carers_allowance_reported", period) > 0)
    preferred = np.where(benunit.any(reported), reported, eligible)
    limited = supplied_input(person, "uc_limited_capability_for_WRA", period)
    if limited is None:
        limited = assessed_lcwra(person, period)
    able = preferred & ~np.asarray(limited, dtype=bool)
    age, earns_enough, pay, hours, *family_head, household_head = elder_then_less_work(
        person, period
    )
    # Only a stated head can displace the elder. Keep the element's usual
    # order in families without one, including in mixed simulations.
    priority = ()
    if family_head:
        (not_head,) = family_head
        has_head = benunit.any(preferred & ~not_head)
        priority = (has_head & earns_enough, not_head)
    # Parts of a taper year are weekly. Compare annual amounts throughout.
    award = candidate if annual is None else annual
    overlap = person("carers_allowance_overlapping_benefits", period)
    payment = np.maximum(award - overlap, 0)
    cancelled = award - overlap < HALF_PENNY
    rank = rank_members(
        person,
        period,
        preferred,
        *priority,
        age,
        earns_enough,
        cancelled,
        pay,
        hours,
        household_head,
    )
    selected = preferred & (rank == 0)
    restricted = (
        partner
        & (benunit.sum(partner) == 2)
        & benunit("partners_care_for_same_severely_disabled_person", period)
    )
    # Trial only elections that would actually displace a limited carer.
    mixed = restricted & benunit.any(able) & benunit.any(selected & ~able)
    if mixed.any():
        moves = _moves_to_non_limited_carer(
            person, period, mixed, able, selected, payment
        )
        selected = np.where(moves, able, selected)
    return np.where(restricted & ~selected, 0, candidate)
