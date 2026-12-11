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
    parameter node, core's tracing view of one (what a traced calculation
    hands a formula), or a mapping of names to leaves to segment leaves from
    several nodes jointly. A leaf in the mapping may itself be a tracing view.
    """
    start, end = datetime(year, 4, 6), datetime(year + 1, 4, 6)
    changes = {start, end}
    schedules = {}
    # A traced calculation passes core's tracing view of a node, which is
    # not a ParameterNode but reads ``children`` from the node it wraps. A
    # leaf read by name, as in ``node.rate``, is a tracing view too and not a
    # Parameter, so test for the values the leaf holds; reading them through
    # the view records the read in the trace.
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
