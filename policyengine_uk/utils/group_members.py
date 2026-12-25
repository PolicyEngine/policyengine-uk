def complete_group_members(situation):
    """Fill a sole empty group after Core has expanded singular entity keys."""
    people = situation.get("people")
    for kind in ("benunits", "households"):
        groups = situation.get(kind)
        if not isinstance(groups, dict):
            continue
        for name, group in groups.items():
            if not isinstance(group, dict) or group.get("members", []) != []:
                continue
            if len(groups) != 1 or not people:
                raise ValueError(
                    f"{kind}.{name} has no members. List its members explicitly."
                )
            # Leave the caller's situation untouched, including nested inputs.
            situation = {
                **situation,
                kind: {name: {**group, "members": list(people)}},
            }
    return situation
