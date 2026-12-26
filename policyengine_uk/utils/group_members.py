from numbers import Real

from policyengine_core.simulations.helpers import transform_to_strict_syntax


def complete_group_members(situation):
    """Leave Core 3.50.3 to fill sole empty groups unless one family is impossible."""
    people = situation.get("people")
    groups = situation.get("benunits")
    if not isinstance(groups, dict) or len(groups) != 1 or not people:
        return situation
    name, group = next(iter(groups.items()))
    if not isinstance(group, dict) or group.get("members", []) != []:
        return situation
    # Core indexes people by their text IDs. A collision otherwise leaves
    # an unassigned row when Core fills an empty group.
    members = list(map(str, people))
    if len(set(members)) != len(members):
        raise ValueError("Person IDs must be distinct after conversion to text.")
    if (
        not _different_homes(situation.get("households"), len(people))
        and sum(_at_least_twenty(person) for person in people.values()) < 3
    ):
        return situation

    # Give the named unit (and its inputs) to the first person. Declare all
    # units before Core sizes the input arrays for the family variables.
    units = {name: {**group, "members": [members[0]]}}
    for person in members[1:]:
        unit = person
        while unit in units:
            unit += "_"
        units[unit] = {"members": [person]}
    return {**situation, "benunits": units}


def _different_homes(households, count):
    # A partial list puts the remaining people in separate homes in Core.
    if isinstance(households, dict):
        for home in households.values():
            if isinstance(home, dict):
                members = transform_to_strict_syntax(home.get("members", []))
                if isinstance(members, list) and 0 < len(members) < count:
                    return True
    return False


def _at_least_twenty(person):
    age = person.get("age")
    ages = age.values() if isinstance(age, dict) else [age]
    return bool(ages) and all(isinstance(a, Real) and a >= 20 for a in ages)
