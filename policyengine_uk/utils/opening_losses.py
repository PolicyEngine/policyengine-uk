"""Refuse a household description that would silently drop someone's loss."""

from policyengine_core.periods import period as period_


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
    names = list(people)
    for group in situation.get("axes") or ():
        for axis in group:
            index = axis.get("index", 0)
            if axis["name"] != name or not -len(names) <= index < len(names):
                continue
            when = axis.get("period")
            year = _calendar_year(
                name, names[index], default_period if when is None else when
            )
            # An axis of one point stands at its minimum.
            ends = ["min"] if group[0]["count"] == 1 else ["min", "max"]
            years.setdefault(year, {})[names[index]] = any(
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
