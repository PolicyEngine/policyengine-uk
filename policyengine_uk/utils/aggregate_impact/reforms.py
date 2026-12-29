"""The standard reform set: loading, building reforms, and responsiveness."""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from numbers import Real
from pathlib import Path
from typing import Mapping, Optional, Sequence

import yaml

from .spec import fiscal_year_label

DEFAULT_REFORMS_PATH = Path(__file__).with_name("standard_reforms.yaml")
_INDEXED = re.compile(r"^(?P<name>[^\[\]]+)\[(?P<index>\d+)\]$")


class ReformSpecError(ValueError):
    pass


@dataclass(frozen=True)
class Responds:
    """What a reform must do to the weighted total of one model variable."""

    variable: str
    direction: str  # "up" or "down"
    minimum: float
    # The reform's smallest yearly effect, in the declared direction, on the
    # pair the minimum was calibrated on (see ``calibrated_minimum``).
    smallest_effect: Optional[float] = None


@dataclass(frozen=True)
class StandardReform:
    id: str
    name: str
    parameters: Mapping = field(default_factory=dict)
    scale: Mapping = field(default_factory=dict)
    responds: Optional[Responds] = None


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")


def calibrated_minimum(smallest_effect: float, fraction: float) -> float:
    """``fraction`` of the smallest yearly effect, rounded down to 2 significant figures."""
    amount = fraction * smallest_effect
    if not amount > 0:
        raise ReformSpecError(
            "a calibrated minimum needs a positive effect and fraction"
        )
    step = 10 ** (math.floor(math.log10(amount)) - 1)
    return float(math.floor(amount / step) * step)


def parse_reforms(raw: Mapping) -> list:
    """Parse a reform file.

    Accepts the standard schema and the reform-cost fixture schema (a
    ``reforms`` list of ``name`` and ``parameters``, with no ``responds``).

    When the file declares ``calibration.fraction``, every ``responds`` must
    give the ``smallest_effect`` it was calibrated on, and its ``minimum``
    must be ``calibrated_minimum(smallest_effect, fraction)``: a minimum
    edited by hand, or an effect updated without its minimum, is refused.
    """
    reforms, seen = [], set()
    fraction = ((raw or {}).get("calibration") or {}).get("fraction")
    if fraction is not None and not 0 < float(fraction) < 1:
        raise ReformSpecError("calibration.fraction must lie between 0 and 1")
    for index, entry in enumerate((raw or {}).get("reforms") or []):
        where = f"reforms[{index}]"
        if not isinstance(entry, Mapping) or not entry.get("name"):
            raise ReformSpecError(f"{where}: needs a name")
        parameters = dict(entry.get("parameters") or {})
        scale = {str(k): float(v) for k, v in (entry.get("scale") or {}).items()}
        if not parameters and not scale:
            raise ReformSpecError(f"{where}: needs parameters or scale")
        for path, factor in scale.items():
            if not factor > 0:
                raise ReformSpecError(
                    f"{where}: scale factor for {path} must be positive"
                )
        responds = None
        if entry.get("responds"):
            r = entry["responds"]
            if r.get("direction") not in ("up", "down"):
                raise ReformSpecError(f"{where}: responds.direction must be up or down")
            minimum = float(r.get("minimum", 0))
            if not r.get("variable") or not minimum > 0:
                raise ReformSpecError(
                    f"{where}: responds needs a variable and a positive minimum"
                )
            smallest = r.get("smallest_effect")
            smallest = None if smallest is None else float(smallest)
            if fraction is not None:
                if smallest is None:
                    raise ReformSpecError(
                        f"{where}: the file is calibrated, so responds needs "
                        "the smallest_effect its minimum was set from"
                    )
                expected = calibrated_minimum(smallest, float(fraction))
                if minimum != expected:
                    raise ReformSpecError(
                        f"{where}: minimum {minimum:,.0f} is not {fraction} of "
                        f"the smallest effect {smallest:,.0f} rounded down to "
                        f"two significant figures ({expected:,.0f})"
                    )
            responds = Responds(str(r["variable"]), r["direction"], minimum, smallest)
        reform_id = str(entry.get("id") or _slug(str(entry["name"])))
        if reform_id in seen:
            raise ReformSpecError(f"{where}: reform id {reform_id!r} is used twice")
        seen.add(reform_id)
        reforms.append(
            StandardReform(reform_id, str(entry["name"]), parameters, scale, responds)
        )
    return reforms


def load_reforms(path=None) -> list:
    with open(path or DEFAULT_REFORMS_PATH) as f:
        return parse_reforms(yaml.safe_load(f))


def _finite_number(value) -> bool:
    return (
        isinstance(value, Real) and not isinstance(value, bool) and math.isfinite(value)
    )


def calibrate(
    reforms: Sequence[StandardReform], results: Sequence[Mapping], fraction: float
) -> dict:
    """Each reform's smallest yearly effect across ``results``, and its minimum.

    ``results`` are measurement result.json mappings, typically one per model
    version of the pair being calibrated on. An effect counts in the
    reform's declared direction. ``calibrate`` refuses a reform that moves the
    wrong way in any year or measurement, and one that lacks a finite target
    change in any result for a year some result records or declares in its
    ``years``: ``measure`` withheld it (``None``), recorded NaN or infinity, or
    never wrote that year.
    """
    out = {}
    for reform in reforms:
        if reform.responds is None:
            continue
        sign = 1.0 if reform.responds.direction == "up" else -1.0
        measured, years = [], set()
        for result in results:
            metric = next(
                (
                    m
                    for m in result.get("metrics", [])
                    if m["id"] == f"reform_targets.{reform.id}"
                ),
                None,
            )
            values = {int(y): v for y, v in (metric or {}).get("values", {}).items()}
            measured.append(values)
            years.update(values, map(int, result.get("years") or ()))
        if not years:
            raise ReformSpecError(f"{reform.id}: a result has no target change")
        unusable = {
            year
            for year in years
            for values in measured
            if not _finite_number(values.get(year))
        }
        if unusable:
            raise ReformSpecError(
                f"{reform.id}: a result has no finite target change in "
                f"{fiscal_year_label(min(unusable))}"
            )
        smallest, year = min(
            (sign * values[year], year) for values in measured for year in years
        )
        if not smallest > 0:
            raise ReformSpecError(
                f"{reform.id}: moves {reform.responds.variable} the wrong way or "
                f"not at all in {fiscal_year_label(year)}"
            )
        out[reform.id] = {
            "smallest_effect": smallest,
            "year": year,
            "minimum": calibrated_minimum(smallest, fraction),
        }
    return out


def parameter_node(root, path: str):
    """Navigate ``a.b[0].c`` from a parameter tree's root."""
    node = root
    for part in path.split("."):
        indexed = _INDEXED.match(part)
        if indexed:
            node = getattr(node, indexed["name"]).brackets[int(indexed["index"])]
        else:
            node = getattr(node, part)
    return node


# Parameter metadata under which a bare year does not mean model year Y on the
# reform-dict route (it means the fiscal year from 6 April), or under which the
# value read at 1 January Y is not the value the model uses for Y.
CALENDAR_DATED_METADATA = ("preserve_calendar_dates", "fiscal_year_blend")


def reform_parameters(
    reform: StandardReform, baseline_parameters, years: Sequence[int]
) -> dict:
    """The parameter-change dict for ``Microsimulation(reform=...)``.

    A scaled parameter gets one bare-year entry per horizon year: the
    baseline's value for that model year times the factor. On the
    reform-dict route a bare year sets model year Y alone, and the processed
    baseline's value at 1 January Y is the value the model uses for Y
    (``convert_to_fiscal_year_parameters`` writes the fiscal year's value
    over the calendar year). Neither holds for a parameter that keeps its
    calendar dates or blends fiscal years, so scaling one is refused. So is a
    reform that names a removed parameter.
    """
    # Imported here because it loads the model, which reading this module's
    # reforms doesn't need.
    from policyengine_uk.utils.parameters import (
        check_reform_names_no_removed_parameter,
    )

    # A removed parameter has no value to scale, so name its replacement first.
    check_reform_names_no_removed_parameter({**reform.parameters, **reform.scale})
    changes = dict(reform.parameters)
    for path, factor in reform.scale.items():
        node = parameter_node(baseline_parameters, path)
        metadata = getattr(node, "metadata", None) or {}
        dated = [key for key in CALENDAR_DATED_METADATA if metadata.get(key)]
        if dated:
            raise ReformSpecError(
                f"{reform.id}: cannot scale {path}, which has {', '.join(dated)}; "
                "write its values with explicit dates instead"
            )
        changes[path] = {
            str(year): float(node(f"{year}-01-01")) * factor for year in years
        }
    return changes


def responsiveness(responds: Responds, changes: Mapping[int, float]) -> tuple:
    """Whether a reform moved its target enough, the right way, in every year.

    ``changes`` maps year to the reformed total minus the baseline total.
    Returns ``(ok, detail)``; ``detail`` names the failing years.
    """
    sign = 1.0 if responds.direction == "up" else -1.0
    failing = []
    for year, change in sorted(changes.items()):
        moved = sign * change
        if not moved >= responds.minimum:
            if change == 0:
                what = "did not move"
            elif moved < 0:
                what = f"moved the wrong way (£{change:,.0f})"
            else:
                what = f"moved only £{change:,.0f}"
            failing.append(
                f"{fiscal_year_label(int(year))}: {responds.variable} {what}"
            )
    if not changes:
        failing.append("no year was measured")
    detail = ""
    if failing:
        detail = (
            f"expected {responds.variable} {responds.direction} by at least "
            f"£{responds.minimum:,.0f} a year; " + "; ".join(failing)
        )
    return not failing, detail
