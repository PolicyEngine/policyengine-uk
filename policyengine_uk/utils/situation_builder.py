"""Name a family and a household for everyone in a situation."""


def with_everyone_in_a_group(system, situation, builder):
    """``situation``, with a group of their own for each person it lists in none.

    Core adds these groups itself, but repeats the listed groups' inputs over
    them: someone in no family would get the neighbours' award. A situation
    whose only group lists nobody stays as it is, because core puts everyone in
    that group. A family listed across two homes raises ValueError.
    """
    situation = builder.explicit_singular_entities(system, situation)
    people = situation.get(system.person_entity.plural)
    if not isinstance(people, dict):
        return situation
    people = [str(person) for person in people]
    completed = dict(situation)
    memberships = {}
    for entity in system.group_entities:
        groups = situation.get(entity.plural)
        if not isinstance(groups, dict) or not groups:
            continue
        roles = [role.plural or role.key for role in entity.roles]
        if not all(isinstance(group, dict) for group in groups.values()):
            continue
        listed = {name: _members(group, roles) for name, group in groups.items()}
        if None in listed.values():
            continue
        memberships[entity.plural] = listed
        placed = set().union(*listed.values())
        left_out = [person for person in people if person not in placed]
        if not left_out or (len(groups) == 1 and not placed):
            continue
        groups = dict(groups)
        names = list(listed)
        for number, person in enumerate(left_out):
            # Where nobody is listed, the inputs are meant for these people.
            # Core takes the groups in turn. Beside somebody who is listed, a
            # group without people is an empty home.
            group = {} if placed else dict(groups[names[number % len(names)]])
            name = person
            while name in groups:
                name += "_"
            groups[name] = {**group, roles[0]: [person]}
        completed[entity.plural] = groups
    validate_family_homes(
        memberships.get("benunits", {}), memberships.get("households", {})
    )
    return completed


def validate_family_homes(families, homes):
    """Check only the memberships entered, before including any inferred groups."""
    if not families or len(homes) < 2:
        return
    home_of = {person: home for home, members in homes.items() for person in members}
    for family, members in families.items():
        if len(members) < 2:
            continue
        occupied = {home_of[person] for person in members if person in home_of}
        if len(occupied) > 1:
            # Report the homes in entry order, independent of member order.
            first, second = [home for home in homes if home in occupied][:2]
            raise ValueError(
                f"Family '{family}' has members in homes '{first}' and '{second}'. "
                "A family belongs to one home."
            )


def _members(group, roles):
    """The people a group lists, in any role, or None if core refuses the list.

    Core takes one name or number instead of a list.
    """
    members = set()
    for role in roles:
        people = group.get(role)
        if people is None:
            continue
        if isinstance(people, (str, int)):
            people = [people]
        if not isinstance(people, list):
            return None
        members.update(map(str, people))
    return members
