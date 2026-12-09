"""Annualise transaction duties over the UK fiscal year."""

from collections.abc import Iterator, Mapping
from datetime import datetime
from types import SimpleNamespace

from policyengine_core.parameters import Parameter, ParameterNode


def fiscal_year_segments(
    node: ParameterNode | Mapping[str, Parameter], year: int
) -> Iterator[tuple[SimpleNamespace, float]]:
    """Yield (rates, share of year) for a flat preserved rate schedule.

    Consumption is uniform from 6 April to 5 April. Apply nonlinear rules,
    such as cigarette minimum duty, within each segment before averaging.
    Value-level ``effective_time`` metadata supports 6pm Budget-day changes;
    dates supplied by ordinary reforms take effect at midnight. Pass a
    mapping of names to leaves to segment leaves from several nodes jointly.
    """
    start, end = datetime(year, 4, 6), datetime(year + 1, 4, 6)
    changes = {start, end}
    schedules = {}
    # From policyengine-core 3.40.1, a traced simulation hands formulas a view
    # of each node or leaf they read that is not an instance of the class it
    # wraps. The view forwards ``children`` and ``values_list``, and recording
    # those reads keeps them in the trace, so test what the object holds.
    leaves = node if isinstance(node, Mapping) else node.children
    for name, parameter in leaves.items():
        values = getattr(parameter, "values_list", None)
        if values is None:
            raise TypeError("Excise rate schedules must contain only parameter leaves")
        schedule = []
        for value in values:
            time = value.metadata.get("effective_time", "00:00:00")
            instant = datetime.fromisoformat(f"{value.instant_str}T{time}")
            schedule.append((instant, value.value))
            if start < instant < end:
                changes.add(instant)
        schedules[name] = sorted(schedule, reverse=True)
    boundaries = sorted(changes)
    for first, last in zip(boundaries, boundaries[1:]):
        rates = {}
        for name, schedule in schedules.items():
            rates[name] = next(value for instant, value in schedule if instant <= first)
        yield SimpleNamespace(**rates), (last - first) / (end - start)
