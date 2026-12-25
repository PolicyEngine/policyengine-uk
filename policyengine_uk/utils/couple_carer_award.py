"""Couple-only carer award selection, without reading its own final awards."""

import numpy as np

from policyengine_uk.utils.supplied_inputs import supplied_input


def _supplied_receipt(person, period, receipt_name, amount_name):
    receipt = supplied_input(person, receipt_name, period)
    if receipt is not None:
        return receipt
    amount = supplied_input(person, amount_name, period)
    return np.zeros(person.count, dtype=bool) if amount is None else amount > 0


def unlimited_carer_benefit_entitlement(person, period):
    """Keep the existing award inference independent of the couple limit.

    Direct inputs remain authoritative; cached formula results are not inputs.
    This mirrors the entitlement reader before the restriction, so the shared
    care-target default does not depend on the awards it now restricts.
    """
    supplied = supplied_input(person, "is_entitled_to_carer_benefit", period)
    if supplied is not None:
        return supplied
    amounts = []
    for name in ("carers_allowance", "carer_support_payment"):
        amount = supplied_input(person, name + "_pre_overlap", period)
        if amount is None:
            amount = person(name + "_pre_couple_limit", period)
        amounts.append(amount)
    receives = supplied_input(person, "receives_carer_benefit", period)
    if receives is None:
        receives = _supplied_receipt(
            person, period, "receives_carers_allowance", "carers_allowance"
        ) | _supplied_receipt(
            person, period, "receives_carer_support_payment", "carer_support_payment"
        )
    return (amounts[0] + amounts[1] > 0) | receives


def stated_carer_benefit(person, period):
    """Who has a carer benefit as a fact entered, not one the model chose."""
    stated = person("carers_allowance_reported", period) > 0
    for name in (
        "is_entitled_to_carer_benefit",
        "receives_carer_benefit",
        "receives_carers_allowance",
        "receives_carer_support_payment",
        "carers_allowance",
        "carer_support_payment",
        "carers_allowance_pre_overlap",
        "carer_support_payment_pre_overlap",
    ):
        supplied = supplied_input(person, name, period)
        if supplied is not None:
            stated = stated | (supplied > 0)
    stated = stated & unlimited_carer_benefit_entitlement(person, period)
    # Where only one partner states one but the couple limit gives it to the
    # other, whose award is larger, the statement doesn't hold. Where both do,
    # the limit's pick between them doesn't cancel either.
    partner = person("is_claimant_or_partner", period)
    both = person.benunit.sum(stated & partner) >= 2
    return stated & (both | person("is_entitled_to_carer_benefit", period))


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
