"""Annualise transaction duties over the UK fiscal year."""

from collections.abc import Iterator, Mapping
from datetime import datetime
from types import SimpleNamespace

from policyengine_core.model_api import max_, min_, where
from policyengine_core.parameters import Parameter, ParameterNode
from policyengine_core.tracers import TracingParameterNode


def fiscal_year_segments(
    node: ParameterNode
    | TracingParameterNode
    | Mapping[str, Parameter | TracingParameterNode],
    year: int,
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
    leaves = node if isinstance(node, Mapping) else node.children
    for name, parameter in leaves.items():
        leaf = (
            parameter.parameter_node
            if issubclass(type(parameter), TracingParameterNode)
            else parameter
        )
        if not issubclass(type(leaf), Parameter):
            raise TypeError("Excise rate schedules must contain only parameter leaves")
        schedule = []
        # Read through the view to record access to a traced leaf.
        for value in parameter.values_list:
            # Core uses year zero for an update with no start date.
            if value.instant_str.startswith("0000"):
                instant = datetime.min
            else:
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


def petrol_and_diesel_rate(duty, relief, in_relief_area):
    """Duty per litre after Rural Fuel Duty Relief.

    The relief repays 5p a litre of duty that has been charged and paid (SI
    2011/2935 regs 2 and 5), so it cannot exceed the duty.
    """
    return where(in_relief_area, duty - min_(relief, max_(duty, 0)), duty)
