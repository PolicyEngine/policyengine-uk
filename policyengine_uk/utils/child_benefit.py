import numpy as np
from policyengine_uk.utils.entered_couples import is_entered_as_couple
from policyengine_uk.utils.rank_members import rank_members
from policyengine_uk.utils.reform_roles import reform_roles
from policyengine_uk.utils.supplied_inputs import is_supplied_input


def parent_peer(person, period, demographic, pair, parent):
    """Find the sole possible partner beside a parent and an older head."""
    age = person("age", period)
    gap = demographic.benefit_unit.presumed_child
    parent_age = person.benunit.max(np.where(parent, age, 0))
    older = pair & (age - parent_age >= gap.minimum_age_gap_at_any_age)
    candidate = person.benunit.any(parent) & person.benunit.any(older)
    if not candidate.any():
        return older, np.zeros(person.count, dtype=bool)
    peer = (
        candidate
        & ~pair
        & (age >= demographic.hbai.dependent_child.age_limit)
        & (np.abs(age - parent_age) < gap.minimum_age_gap)
        & ~person("is_hbai_dependent_child", period)
        & ~person("is_child_or_qualifying_young_person_for_child_benefit", period)
    )
    peer &= person.benunit.sum(peer) == 1
    if peer.any():
        peer &= person.benunit.project(is_entered_as_couple(person.benunit, period))
    return older, peer


def separate_recipients(person, period, parameters):
    """Identify reports outside a couple with an award of its own.

    Two reports alone do not distinguish duplicate reports of one award.
    Keep the joint reform's single assessment and current role overrides.
    """
    report = person("child_benefit_reported", period)
    if not (report > 0).any() or not is_supplied_input(
        person, "child_benefit_reported", period, report
    ):
        return None
    p = parameters(period)
    if p.gov.contrib.conservatives.cb_hitc_household:
        return None
    minimum = p.household.demographic.hbai.dependent_child.age_limit
    recipient = (report > 0) & (person("age", period) >= minimum)
    if not (person.benunit.sum(recipient) > 1).any():
        return None
    pair, marked = reform_roles(person, period, identify_pair=True)
    # When the inferred pair are both reporting, identify the parent's
    # partner before assigning the grandparent's independent award.
    both = (
        ~marked
        & (person.benunit.sum(recipient) == 2)
        & (person.benunit.sum(pair & recipient) == 2)
    )
    if both.any():
        parent = pair & person("is_parent", period)
        _, peer = parent_peer(person, period, p.household.demographic, pair, parent)
        children = person("is_child_benefit_payable_for_person", period)
        replace = both & person.benunit.any(peer) & (person.benunit.sum(children) >= 2)
        pair = np.where(replace, parent | peer, pair)
    roles = person("is_claimant_or_partner", period)
    separate = (
        recipient
        & ~pair
        & (~marked | roles)
        & (person.benunit.sum(pair) == 2)
        & person.benunit.any(pair & recipient)
    )
    if not separate.any():
        return None
    return separate, np.where(recipient & (pair | separate), report, 0), pair


def separate_awards(person, period, parameters, split, *, neutralized=False):
    """Each independent report and the couple's combined reports, before rounding.

    Apply the family's opt-out choice to each award using its own payer's
    income. Both partners need the same base if pension relief changes
    which of them pays the charge.
    """
    separate, report, _ = split
    liable = person("is_liable_for_child_benefit_charge", period)
    pair_total = person.benunit.sum(np.where(separate, 0, report))
    award = np.where(separate, report, pair_total)
    opts_out = person.benunit("child_benefit_opts_out", period)
    if opts_out.any() and not neutralized:
        hmrc = parameters(period).gov.hmrc
        band = hmrc.income_tax.charges.CB_HITC
        income = person("child_benefit_charge_income", period)
        pair_income = person.benunit.sum(np.where(liable & ~separate, income, 0))
        share = child_benefit_charge_share(
            np.where(separate, income, pair_income),
            band.phase_out_start,
            band.phase_out_end,
        )
        withheld = (
            opts_out & (share > 0) & (share >= hmrc.child_benefit.opt_out_charge_share)
        )
        award = np.where(withheld, 0, award)
    return award


def chargeable_child_benefit(person, period, parameters):
    paid = person.benunit("child_benefit", period)
    split = separate_recipients(person, period, parameters)
    if split is not None:
        awards = separate_awards(person, period, parameters, split)
        paid = np.where(person.benunit.any(split[0]) & (paid > 0), awards, paid)
    return round_down_to_pounds(paid)


def charge_income(person, period, parameters, members=None):
    """Preserve whole-pound charge steps when Core stores income in float32."""
    tax = parameters(period).gov.hmrc.income_tax
    if not tax.rates.dividend_tax_credit:
        income = person("adjusted_net_income", period)
        if members is None:
            return income
        return person.benunit.sum(np.where(members, income, 0))

    from policyengine_uk.utils.income_tax_allocation import (
        adjusted_net_income_for_thresholds,
    )

    income = adjusted_net_income_for_thresholds(person, period, tax)
    if members is not None:
        income = np.round(person.benunit.sum(np.where(members, income, 0)), 6)
    # A ninth of a penny below a step can store as the step itself.
    # Use the preceding float only where that would change the whole pounds.
    stored = income.astype(np.float32)
    return np.where(
        np.floor(stored) > np.floor(income),
        np.nextafter(stored, np.float32(-np.inf)),
        stored,
    )


def charge_payer(person, period, members):
    """Rank eligible members by whole pence, then recipient, age and head."""
    income = np.rint(person("adjusted_net_income", period).astype(np.float64) * 100)
    # ITEPA 2003 s. 681B: a partner must exceed the recipient’s income.
    no_award = person("child_benefit_reported", period) <= 0
    return (
        rank_members(person, period, members, -income, no_award, -person("age", period))
        == 0
    )


def child_benefit_charge_share(
    income: np.ndarray, phase_out_start: float, phase_out_end: float
) -> np.ndarray:
    """Bound the charge share, treating nonpositive taper widths as a cliff."""
    income = np.asarray(income)
    width = phase_out_end - phase_out_start
    share = np.divide(
        np.maximum(income - phase_out_start, 0),
        width,
        out=np.asarray(income > phase_out_start, dtype=float),
        where=width > 0,
    )
    return np.clip(share, 0, 1)


def child_benefit_charge_percentage(
    income: np.ndarray, phase_out_start: float, phase_out_end: float
) -> np.ndarray:
    """The appropriate percentage of ITEPA 2003 s. 681C(2), as a fraction.

    One percentage point per hundredth of the phase-out band crossed (per £200
    from 2024-25), capped at 100 and rounded down to a whole number
    (s. 681C(3)(b)). Worked in float64, multiplying before dividing. With
    whole-pound band edges, an income on an exact step (exact in float32 too,
    below £16.7m) gives an integer-valued quotient, which IEEE division returns
    exactly, so no slack is added: slack would round a penny income just
    below a step up to it. A nonpositive band width is a cliff (100 points
    above the start).
    """
    income = np.asarray(income, dtype=np.float64)
    width = float(phase_out_end) - float(phase_out_start)
    excess = np.maximum(income - float(phase_out_start), 0)
    if width > 0:
        points = np.minimum(excess * 100 / width, 100)
    else:
        points = np.where(income > float(phase_out_start), 100.0, 0.0)
    return np.floor(points) / 100


def round_down_to_pounds(amount: np.ndarray) -> np.ndarray:
    """ITEPA 2003 s. 681C(3)(a): amounts not a whole number of pounds are
    rounded down. The amount is first taken to the nearest penny in float64,
    so that £4,199 stored as 4,198.9995 is not rounded down to £4,198, then
    to whole pounds by integer division of the pence. Child Benefit totals and
    charges are whole pence (weekly rates in pence, and whole percentage
    points of whole pounds), so the penny step loses nothing."""
    pence = np.round(np.asarray(amount, dtype=np.float64) * 100)
    return np.floor_divide(pence, 100)
