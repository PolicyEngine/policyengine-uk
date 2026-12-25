from policyengine_core.simulations.helpers import transform_to_strict_syntax


def complete_group_members(situation):
    """Fill only unambiguous groups after Core has expanded singular entity keys."""
    people = situation.get("people")
    for kind in ("benunits", "households"):
        groups = situation.get(kind)
        if not isinstance(groups, dict):
            continue
        for name, group in groups.items():
            if not isinstance(group, dict) or group.get("members", []) != []:
                continue
            if len(groups) != 1 or not people:
                continue
            if kind == "benunits" and not _one_family(
                people, group, situation.get("households")
            ):
                continue
            # Leave the caller's situation untouched, including nested inputs.
            situation = {
                **situation,
                kind: {name: {**group, "members": list(people)}},
            }
    return situation


def _values(value):
    return list(value.values()) if isinstance(value, dict) else [value]


def _one_family(people, family, households):
    # Core defaults to one home when households are omitted. A partial
    # members list, however, creates separate homes for omitted people.
    if households == {}:
        # Core creates one home per person for an empty mapping.
        return len(people) == 1
    if households is not None:
        if not isinstance(households, dict) or len(households) != 1:
            return False
        home = next(iter(households.values()))
        if not isinstance(home, dict):
            return False
        members = transform_to_strict_syntax(home.get("members", []))
        if members and set(members) != set(map(str, people)):
            return False

    if len(people) == 1:
        return True

    adults = 0
    for person in people.values():
        ages = _values(person.get("age"))
        if not ages or not all(isinstance(age, (int, float)) for age in ages):
            return False
        # Membership is fixed across periods. Leave changes of status to
        # the caller, as well as inputs without an age.
        if all(age >= 18 for age in ages):
            adults += 1
        elif any(age >= 18 for age in ages):
            return False

    markers = _values(family.get("is_couple", {})) + [
        relation == "COUPLE" for relation in _values(family.get("relation_type", {}))
    ]
    if adults == 1:
        return not any(markers)
    return adults == 2 and bool(markers) and all(flag is True for flag in markers)
