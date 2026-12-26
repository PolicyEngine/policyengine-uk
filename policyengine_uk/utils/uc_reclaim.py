"""Check UC reclaim months before Core keys a month by year and month."""

from policyengine_core.periods import period as parse_period


RECLAIM_OUTPUTS = frozenset(
    {
        "uc_first_reclaim_supported",
        "uc_first_reclaim_surplus",
        "uc_first_reclaim_pre_benefit_cap",
    }
)
RECLAIM_VARIABLES = RECLAIM_OUTPUTS | frozenset(
    {
        "uc_reclaim_earnings",
        "uc_reclaim_maximum_amount",
        "uc_reclaim_work_allowance",
        "uc_reclaim_stage",
        "uc_reclaim_unearned_income",
        "uc_reclaim_minimum_income_floor",
    }
)


def check_reclaim_start(period):
    """Refuse to read from a date other than the first of a month."""
    # Parse the original key. str(Period) has already lost a monthly start day.
    if period is None:
        return
    if parse_period(period).start.day != 1:
        raise ValueError(
            "Use one calendar month starting on the first for UC reclaims."
        )


def check_reclaim_calculation(variable_name, period):
    """Refuse to work out a reclaim for anything but one calendar month.

    Core answers a yearly request before a formula sees it: with December's
    decision, or with the sum of the months' amounts, which is no award.
    """
    check_reclaim_start(period)
    if variable_name not in RECLAIM_OUTPUTS or period is None:
        return
    parsed = parse_period(period)
    if parsed.unit != "month" or parsed.size != 1:
        raise ValueError(f"Calculate {variable_name} for one calendar month.")


def check_reclaim_input(period):
    """Accept one calendar month, written one way.

    Core before 3.49.27 kept inputs under the text supplied, so a second
    spelling of a month could replace another household's amount. Later cores
    read every spelling as the same month; the rule stays.
    """
    check_reclaim_start(period)
    parsed = parse_period(period)
    if parsed.unit != "month" or parsed.size != 1:
        raise ValueError("Supply each UC reclaim input for one calendar month.")
    if str(period) != str(parsed):
        raise ValueError(
            f"Write this UC reclaim month as {str(parsed)!r}, not {str(period)!r}."
        )


def check_reclaim_situation(situation, default_period):
    """Check every reclaim month in a situation that describes its entities."""
    benunits = situation.get("benunits")
    for unit in benunits.values() if isinstance(benunits, dict) else ():
        if not isinstance(unit, dict):
            continue
        for name in RECLAIM_VARIABLES.intersection(unit):
            values = unit[name]
            for month in values if isinstance(values, dict) else [default_period]:
                if month is not None:
                    check_reclaim_input(month)

    for dimension in situation.get("axes") or ():
        for axis in dimension:
            if isinstance(axis, dict) and axis.get("name") in RECLAIM_VARIABLES:
                month = axis.get("period", default_period)
                if month is not None:
                    check_reclaim_input(month)
