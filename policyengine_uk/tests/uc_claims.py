"""Who counts a non-dependant for Universal Credit in synthetic households
where each family lives in one household and shares a private tenancy."""

import numpy as np


def _by_family(sim, variable, period):
    return np.asarray(sim.calculate(variable, period)).astype(bool)


def _household_of_family(sim):
    benunit, household = sim.populations["benunit"], sim.populations["household"]
    homes = np.zeros(benunit.count, dtype=int)
    homes[benunit.members_entity_id] = household.members_entity_id
    return homes


def default_uc_claim(sim, period):
    """The claim that counts a person with no recorded history: the household
    head's family's if it owes the rent and claims, else the first tenant
    family's that does. The model assumes this order (UC Regs 2013 Sch 4
    para 9(2)(f) sets none)."""
    members = sim.populations["benunit"].members_entity_id
    claims = _by_family(sim, "is_uc_eligible", period) & _by_family(
        sim, "claims_universal_credit", period
    )
    liable = np.zeros(claims.size, dtype=bool)
    np.logical_or.at(
        liable, members, _by_family(sim, "is_liable_for_household_rent", period)
    )
    claims &= liable
    head = _by_family(sim, "benunit_contains_household_head", period)
    homes = _household_of_family(sim)
    order = np.where(claims, np.where(head, -1, np.arange(claims.size)), np.inf)
    first = np.full(homes.max() + 1, np.inf)
    np.minimum.at(first, homes, order)
    return claims & (order == first[homes])


def counting_family(sim, period):
    """For each person, the index of the family whose claim counts them as a
    non-dependant, or -1."""
    homes = _household_of_family(sim)
    claim = np.asarray(sim.calculate("uc_non_dependant_claim", period)).astype(int)
    home_of_person = homes[sim.populations["benunit"].members_entity_id]
    families = [np.flatnonzero(homes == h) for h in range(homes.max() + 1)]
    return np.array(
        [
            families[h][c - 1] if 0 < c <= len(families[h]) else -1
            for h, c in zip(home_of_person, claim)
        ]
    )
