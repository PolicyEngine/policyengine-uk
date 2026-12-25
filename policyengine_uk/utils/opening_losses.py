"""Refuse a household description that would silently drop someone's loss."""

from numbers import Integral

from policyengine_core.periods import period as period_
from policyengine_core.simulations.simulation_builder import SimulationBuilder


def _is_positive(variable, amount):
    """Whether the engine would store ``amount``, a number or its text, as
    more than zero. It reports an amount that it can't read itself."""
    try:
        return bool(variable.check_set_value(amount) > 0)
    except ValueError:
        return False


def _calendar_year(name, person, when):
    """The year that an entry is for, as a number.

    The engine also takes a month, a day or several years here. It stores a
    month or a day for the whole year that starts then, over or under what
    other people gave, and the model has no balance for any other period.
    """
    year = str(period_(when))
    if not year.isdigit():
        raise ValueError(
            f"{name} for {person} is given for {when}. Give it for one whole "
            f"year, such as 2025."
        )
    return int(year)


def _number_of(entity, situation):
    """How many of ``entity`` the engine makes for one copy of the situation:
    those listed, and one for each person in none of them, or a single one for
    everybody where none is listed."""
    listed = situation.get(entity.plural)
    if entity.is_person or not listed:
        return len(situation["people"]) if entity.is_person else 1
    members = set()
    for group in listed.values():
        people = (group or {}).get("members") or ()
        members.update([people] if isinstance(people, str) else people)
    return len(listed) + len(set(situation["people"]) - members)


def _person_of_axis(name, axis, group, situation, system):
    """The person whose amount an axis over ``name`` sets, in every copy.

    The engine repeats the people for each point and writes to every n-th row
    from the index, where n is the number of people, or of households or
    families if the first axis beside this one is over a variable of theirs.
    So only an index from 0 to n - 1, with as many of those as people, sets one
    person's amount in all the copies. Others can set another person's, or
    one copy only, without an error.
    """
    names = list(situation["people"])
    index = axis.get("index", 0)
    if not isinstance(index, Integral) or not 0 <= index < len(names):
        raise ValueError(
            f"An axis over {name} has the index {index}. Give the person's place "
            f"in the list of people, from 0 to {len(names) - 1}."
        )
    first = system.get_variable(group[0]["name"])
    if first is not None and _number_of(first.entity, situation) != len(names):
        raise ValueError(
            f"An axis over {name} is in a group whose first axis is over "
            f"{first.name}, which belongs to a {first.entity.key}, and there are "
            f"not as many of those as people. Put it in a group of its own, or in "
            f"one whose first axis is over a variable of a person."
        )
    return names[index]


def _positive_by_year(situation, name, default_period, system):
    """For each year, the people given an amount, each with whether it can be
    more than zero.

    Follows the order in which the engine stores the entries: the people in
    turn, and then the axes, which replace a person's own amount.
    """
    variable = system.get_variable(name)
    if variable is None or variable.is_neutralized:
        return {}
    people = situation.get("people") or {}
    years = {}
    for person, inputs in people.items():
        values = inputs.get(name) if isinstance(inputs, dict) else None
        if not isinstance(values, dict):
            values = {default_period: values}
        for when, amount in values.items():
            if amount is None:
                continue
            year = _calendar_year(name, person, when)
            given = years.setdefault(year, {})
            if str(when) != str(year) and given.keys() - {person}:
                # The engine starts the year again for another spelling.
                raise ValueError(
                    f"{name} for {person} is given for {when}, which means "
                    f"{year}. The engine would then drop the amounts that other "
                    f"people gave for {year}. Write {year} for everyone."
                )
            given[person] = _is_positive(variable, amount)
    for group in situation.get("axes") or ():
        for axis in group:
            if axis["name"] != name:
                continue
            person = _person_of_axis(name, axis, group, situation, system)
            when = axis.get("period")
            year = _calendar_year(
                name, person, default_period if when is None else when
            )
            # An axis of one point stands at its minimum.
            ends = ["min"] if group[0]["count"] == 1 else ["min", "max"]
            years.setdefault(year, {})[person] = any(
                _is_positive(variable, axis[end]) for end in ends
            )
    return years


def check_opening_losses(situation, default_period, system):
    """Every person needs an opening balance where one is given for anybody.

    The engine stores an input for everyone at once, so a person left out of
    ``loss_relief`` for a year gets zero. That is right for someone with no
    earlier loss. For someone whose household description gives one, in their
    own inputs or through an axis, it would wipe out the loss that the model
    carries forward for them.
    """
    # One person, family or household may be given without a name.
    situation = SimulationBuilder().explicit_singular_entities(system, situation)
    if not situation.get("people"):
        return
    openings, losses = (
        _positive_by_year(situation, name, default_period, system)
        for name in ("loss_relief", "trading_loss")
    )
    for year in sorted(openings):
        for name in situation["people"]:
            if name in openings[year]:
                continue
            # A person's own opening balance replaces everything before it.
            own = [when for when in openings if when < year and name in openings[when]]
            start = max(own, default=0)
            if (own and openings[start][name]) or any(
                given.get(name)
                for when, given in losses.items()
                if start <= when < year
            ):
                raise ValueError(
                    f"loss_relief is given for {year} for another person but not "
                    f"for {name}, who has an earlier trading loss. The engine "
                    f"would read {name}'s opening loss as zero. Give every "
                    f"person's loss_relief for {year}, or nobody's."
                )
