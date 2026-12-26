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
            # Match Core's person IDs directly, without rounding large integers.
            members = list(map(str, people))
            if kind == "benunits" and not _one_family(
                people, members, group, situation.get("households")
            ):
                # Core now puts everyone in a sole empty group. Keep separate
                # claimants apart when the inputs do not establish one family.
                units = groups.copy()
                for person in members:
                    unit = person
                    while unit in units:
                        unit += "_"
                    units[unit] = {"members": [person]}
                situation = {**situation, kind: units}
                continue
            situation = {
                **situation,
                kind: {name: {**group, "members": members}},
            }
    return situation


def _values(value):
    return list(value.values()) if isinstance(value, dict) else [value]


def _one_family(people, person_ids, family, households):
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
        if members and set(members) != set(person_ids):
            return False

    if len(people) == 1:
        return True

    adults = 0
    roles_match = True
    for person in people.values():
        ages = _values(person.get("age"))
        if not ages or not all(isinstance(age, (int, float)) for age in ages):
            return False
        # Membership is fixed across periods. Leave changes of status to
        # the caller, as well as inputs without an age.
        adult = all(age >= 18 for age in ages)
        if adult:
            adults += 1
        elif any(age >= 18 for age in ages):
            return False
        roles = _values(person.get("is_claimant_or_partner", {}))
        if any(role is not adult for role in roles):
            roles_match = False

    markers = _values(family.get("is_couple", {})) + [
        relation == "COUPLE" for relation in _values(family.get("relation_type", {}))
    ]
    if adults == 1:
        return not any(markers)
    # Marriage declares a couple, but unmarried partners can be a couple too.
    # Two individual claimant flags could instead be two single claimants.
    if not markers and roles_match:
        markers = _values(family.get("is_married", {}))
    return adults == 2 and bool(markers) and all(flag is True for flag in markers)
