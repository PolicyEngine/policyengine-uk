"""Annualise transaction duties over the UK fiscal year."""

from collections.abc import Iterator, Mapping
from datetime import datetime
from types import SimpleNamespace

from policyengine_core.parameters import Parameter, ParameterNode
from policyengine_core.tracers.tracing_parameter_node_at_instant import (
    TracingParameterNode,
)


def _untraced(parameter):
    """The parameter or node behind a traced simulation's wrapper, for type
    checks only. From policyengine-core 3.38
    (PolicyEngine/policyengine-core#664) a traced simulation hands formulas
    its parameter tree wrapped, and every node or leaf read through it is
    wrapped too, so it is not an instance of Parameter or ParameterNode. The
    schedules still read through the wrapper, so the reads stay recorded at
    each node or leaf path."""
    if isinstance(parameter, TracingParameterNode):
        return parameter.parameter_node
    return parameter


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
    several nodes jointly.
    """
    start, end = datetime(year, 4, 6), datetime(year + 1, 4, 6)
    changes = {start, end}
    schedules = {}
    leaves = node.children if isinstance(_untraced(node), ParameterNode) else node
    for name, parameter in leaves.items():
        if not isinstance(_untraced(parameter), Parameter):
            raise TypeError("Excise rate schedules must contain only parameter leaves")
        schedule = []
        for value in parameter.values_list:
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
