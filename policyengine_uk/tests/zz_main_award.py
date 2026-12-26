"""Couple-only carer award selection, without reading its own final awards."""

import numpy as np

from policyengine_uk.utils.supplied_inputs import supplied_input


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
    eligible reported recipient, then an eligible benefit-unit head, then the
    eldest eligible partner (stable member order breaks age ties). Other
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
    head = preferred & person("is_benunit_head", period)
    preferred = np.where(benunit.any(head), head, preferred)
    rank = person.get_rank(benunit, -person("age", period), condition=preferred)
    selected = preferred & (rank == 0)
    restricted = (
        partner
        & (benunit.sum(partner) == 2)
        & benunit("partners_care_for_same_severely_disabled_person", period)
    )
    return np.where(restricted & ~selected, 0, candidate)


from policyengine_core.commons.formulas import WEEKS_IN_YEAR


def carers_allowance_annual_award(parts):
    """The annual award the parts of the year add up to."""
    return sum(share * weekly * WEEKS_IN_YEAR for share, weekly in parts)



def carers_allowance_shares_of_year(person, period, parts):
    """From carers_allowance_weekly_by_part_of_year's parts: the share of the
    year in which the person has an award before the couple restriction, and
    the share in which the restriction leaves it with them. Where both
    partners have the same weekly award in a part, the restriction prefers the
    one with the larger award over the year, so a partner below the earnings
    limit keeps the award all year at any taper rate of zero or more."""
    annual = carers_allowance_annual_award(parts)
    candidate = kept = 0
    for share, weekly in parts:
        selected = limit_carer_benefit_to_one_partner(person, period, weekly, annual)
        candidate = candidate + share * (weekly > 0)
        kept = kept + share * (selected > 0)
    return candidate, kept

