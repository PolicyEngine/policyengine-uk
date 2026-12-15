"""Check UC assessment starts before Core keys a month by year and month."""

from policyengine_core.periods import period as parse_period


RECLAIM_VARIABLES = frozenset(
    {
        "uc_reclaim_earnings",
        "uc_reclaim_maximum_amount",
        "uc_reclaim_work_allowance",
        "uc_reclaim_stage",
        "uc_reclaim_unearned_income",
        "uc_reclaim_minimum_income_floor",
        "uc_first_reclaim_supported",
        "uc_first_reclaim_surplus",
        "uc_first_reclaim_pre_benefit_cap",
    }
)


def check_reclaim_start(period):
    # Parse the original key. str(Period) has already lost a monthly start day.
    if period is None:
        return None
    parsed = parse_period(period)
    if parsed.start.day != 1:
        raise ValueError(
            "Use one calendar month starting on the first for UC reclaims."
        )
    return parsed


def normalize_reclaim_situation(situation, default_period):
    """Validate dates and use Core's storage keys on the builder's private copy."""
    benunits = situation.get("benunits")
    if isinstance(benunits, dict):
        for unit in benunits.values():
            if not isinstance(unit, dict):
                continue
            for name in RECLAIM_VARIABLES.intersection(unit):
                values = unit[name]
                if isinstance(values, dict):
                    # Core looks up the supplied spelling but buffers str(Period).
                    unit[name] = {
                        str(check_reclaim_start(key)): value
                        for key, value in values.items()
                    }
                else:
                    check_reclaim_start(default_period)

    for dimension in situation.get("axes") or ():
        for axis in dimension:
            if isinstance(axis, dict) and axis.get("name") in RECLAIM_VARIABLES:
                start = check_reclaim_start(axis.get("period", default_period))
                if start is not None:
                    axis["period"] = str(start)
