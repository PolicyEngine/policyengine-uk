"""Refuse a household description that would silently drop someone's loss."""

from policyengine_core.periods import period as period_


def _amounts_by_year(inputs, name, default_period):
    values = inputs.get(name)
    if not isinstance(values, dict):
        values = {default_period: values}
    return {
        period_(when).start.year: value
        for when, value in values.items()
        if value is not None
    }


def check_opening_losses(situation, default_period):
    """Every person needs an opening balance where one is given for anybody.

    The engine stores an input for everyone at once, so a person left out of
    ``loss_relief`` for a year gets zero. That is right for someone with no
    earlier loss. For someone whose household description gives one, it would
    wipe out the loss that the model carries forward for them.
    """
    people = {
        name: inputs
        for name, inputs in (situation.get("people") or {}).items()
        if isinstance(inputs, dict)
    }
    openings = {
        name: _amounts_by_year(inputs, "loss_relief", default_period)
        for name, inputs in people.items()
    }
    for year in sorted({year for given in openings.values() for year in given}):
        for name, inputs in people.items():
            if year in openings[name]:
                continue
            losses = _amounts_by_year(inputs, "trading_loss", default_period)
            earlier = [*losses.items(), *openings[name].items()]
            if any(when < year and amount > 0 for when, amount in earlier):
                raise ValueError(
                    f"loss_relief is given for {year} for another person but not "
                    f"for {name}, who has an earlier trading loss. The engine "
                    f"would read {name}'s opening loss as zero. Give every "
                    f"person's loss_relief for {year}, or nobody's."
                )
