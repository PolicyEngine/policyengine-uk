"""Claimant and partner for reforms assessed on the couple's joint income."""

import numpy as np

from policyengine_uk.utils.entered_couples import is_entered_as_couple
from policyengine_uk.utils.rank_members import rank_members
from policyengine_uk.utils.state_pension import split_amount_rows
from policyengine_uk.utils.supplied_inputs import is_supplied_input, supplied_input
from policyengine_uk.utils.unrelated_inputs import entered_in_period


def single_claimant(person, period):
    """An entered SINGLE, excluding omitted rows and conflicting couple entries.

    A false is_couple alone can just be a default in a saved situation.
    """
    units = person.simulation.populations["benunit"]
    relation = supplied_input(units, "relation_type", period)
    if relation is None:
        return np.zeros(person.count, dtype=bool)
    single = split_amount_rows(units, "relation_type", period, relation)
    return units.project(single & ~is_entered_as_couple(units, period))


def entered(population, name, period):
    return entered_in_period(population, name, period)


def reform_roles(person, period, *, identify_pair=False):
    """Return couple members and which families supplied their own roles.

    Keep false entries beside a named claimant. An entirely false family
    can be a set of defaults from a saved situation.
    """
    name = "is_claimant_or_partner"
    roles = person(name, period)
    value = supplied_input(person, name, period)
    supplied = np.zeros(person.count, dtype=bool)
    if value is not None:
        supplied = person.benunit.any(value)
        # More than two named claimants can include an independent
        # recipient. Find the couple within those names when requested.
        multiple = identify_pair & (person.benunit.sum(value) > 2)
        if not supplied.all() or multiple.any():
            system = person.simulation.tax_benefit_system
            infer = system.variables[name].get_formula(period)
            inferred = infer(person, period, system.parameters)
            roles = np.where(supplied, roles, inferred)
            roles = np.where(multiple, roles & inferred, roles)
    single = single_claimant(person, period) & ~supplied
    if single.any():
        rank = rank_members(
            person, period, roles, ~person("is_parent", period), -person("age", period)
        )
        # A calculated head is just the eldest member. Only check the
        # origin of a head who would displace the usual single claimant.
        head = person("is_benunit_head", period)
        eligible = single & roles & head & person("is_hbai_adult", period)
        override = eligible & (rank > 0) & (person.benunit.sum(eligible) == 1)
        claimant = rank == 0
        if override.any() and is_supplied_input(
            person, "is_benunit_head", period, head
        ):
            claimant = np.where(person.benunit.any(override), override, claimant)
        roles = roles & (~single | claimant)
    return roles, supplied
