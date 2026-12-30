"""Combine one side's parts into the result of measuring it in one process.

The Aggregate impact workflow measures each side (base and head) in parts:
current law over the horizon on the runner that compares the two sides, and
the counted-once check and the standard reforms in shares, each on a runner
of its own (``measure``'s ``part`` and ``share``). ``merge_parts`` reads the
current-law result and every share's result and gives one result in the
schema that ``measure`` writes, with the figures, checks and their order of
one measurement of the whole, which ``compare`` reads like any other.

Parts combine only when they are of one measurement: the same side,
provenance, years, partition and installed packages, a model that did not
change, and every share present once, none of them crashed. Otherwise
``merge_parts`` raises ``PartsError`` naming every problem, on one line, so
that the report's "measurement crashed" message shows them all.
"""

from __future__ import annotations

import copy
from typing import Mapping, Sequence

from .measure import (
    GUARD_NOT_REQUESTED,
    MODEL_UNCHANGED,
    SHARED_PARTS,
    Recorder,
    _finite_metrics_check,
    record_guard_checks,
    record_model_unchanged,
    record_reform_runs,
)


class PartsError(ValueError):
    """A side's parts cannot be combined: one is missing, crashed, or comes
    from another measurement."""


def last_line(error) -> str:
    """The last line of an error or traceback: its type and message."""
    lines = [line.strip() for line in str(error or "").splitlines() if line.strip()]
    return lines[-1] if lines else "no error was recorded"


def share_name(part: Mapping) -> str:
    k, n = part["share"]
    return f"{part['name']} share {k} of {n}"


def model_unchanged(result: Mapping) -> bool:
    """Whether a part's model files stayed the same while it was measured."""
    return any(
        check["id"] == MODEL_UNCHANGED and check["status"] == "pass"
        for check in result.get("checks") or []
    )


def _shares_by_part(parts: Sequence[Mapping], problems: list) -> dict:
    """Each shared part's results in share order, or None where one is
    missing, crashed or did not measure."""
    found = {name: {} for name in SHARED_PARTS}
    counts = {name: set() for name in SHARED_PARTS}
    for result in parts:
        part = result.get("part") or {}
        if part.get("name") not in SHARED_PARTS:
            problems.append(
                f"a result of part {part.get('name') or 'all'!r} is not a share"
            )
            continue
        k, n = part["share"]
        counts[part["name"]].add(n)
        if k in found[part["name"]]:
            problems.append(f"{share_name(part)} has two results")
        found[part["name"]][k] = result
    ordered = {}
    for name in SHARED_PARTS:
        if not counts[name]:
            problems.append(f"no {name} share has a result")
            ordered[name] = None
            continue
        if len(counts[name]) > 1:
            problems.append(
                f"the {name} shares are shares of different counts "
                f"({', '.join(map(str, sorted(counts[name])))})"
            )
            ordered[name] = None
            continue
        (n,) = counts[name]
        for k in sorted(set(found[name]) - set(range(1, n + 1))):
            problems.append(f"{name} share {k} of {n} is not a share")
        shares = []
        for k in range(1, n + 1):
            result = found[name].get(k)
            if result is None:
                problems.append(f"{name} share {k} of {n} has no result")
            elif result.get("status") == "crashed":
                problems.append(
                    f"{name} share {k} of {n} crashed: {last_line(result.get('error'))}"
                )
            elif result.get("status") != "ok":
                problems.append(
                    f"{name} share {k} of {n} was {result.get('status')}: "
                    f"{result.get('reason') or 'no reason was recorded'}"
                )
            else:
                shares.append(result)
        ordered[name] = shares if len(shares) == n else None
    return ordered


def _same_measurement(current_law: Mapping, shares: Sequence[Mapping], problems):
    """Problems with shares that are not of the current-law part's measurement."""
    side = current_law.get("label")
    runtime = current_law.get("runtime") or {}
    unchanged = [current_law] if model_unchanged(current_law) else []
    for result in shares:
        name = share_name(result["part"])
        if result.get("label") != side:
            problems.append(
                f"{name} has the label {result.get('label')!r}, not {side!r}"
            )
        for key, what in (
            ("provenance", "a different provenance"),
            ("years", "different years"),
            ("partition", "a different partition"),
        ):
            if result.get(key) != current_law.get(key):
                problems.append(f"{name} has {what}")
        installed = (result.get("runtime") or {}).get("distributions_sha256")
        if installed != runtime.get("distributions_sha256"):
            problems.append(f"{name} ran with different installed packages")
        if model_unchanged(result):
            unchanged.append(result)
    # Parts whose model changed while they ran have no fingerprint; the
    # others must have measured one model.
    if unchanged:
        first = unchanged[0]["runtime"].get("policyengine_uk_fingerprint")
        for result in unchanged[1:]:
            if result["runtime"].get("policyengine_uk_fingerprint") != first:
                problems.append(
                    f"{share_name(result['part'])} measured a different model"
                )


def _each_once(what: str, verb: str, every: Sequence, chosen: Sequence, problems):
    """Problems unless ``chosen`` holds each of ``every`` exactly once."""
    seen = set()
    for item in chosen:
        if item in seen:
            problems.append(f"the {what} {item} is {verb} twice")
        elif item not in every:
            problems.append(f"{item} is not one of the {what}s")
        seen.add(item)
    for item in every:
        if item not in seen:
            problems.append(f"the {what} {item} is not {verb}")


def _shares_of(shares: Sequence[Mapping], name: str, problems) -> list:
    """What every share of ``name`` is a share of, if they agree."""
    lists = [share["part"].get("of") for share in shares]
    if any(items != lists[0] for items in lists):
        problems.append(f"the {name} shares are shares of different lists")
    return list(lists[0] or [])


def merge_guards(shares: Sequence[Mapping], problems: list) -> dict:
    """The published counted-once result of one check of every component,
    from the published results of the shares (``publishable_guard``)."""
    guards = [share["guard"] for share in shares]
    if any(guard.get("status") != "ran" for guard in guards):
        if any(guard != guards[0] for guard in guards):
            problems.append("the counted-once shares did not all run alike")
        return copy.deepcopy(guards[0])
    for key in ("year", "tolerance"):
        if any(guard.get(key) != guards[0].get(key) for guard in guards):
            problems.append(f"the counted-once shares have different {key}s")
    every = _shares_of(shares, "counted-once", problems)
    # One check of the whole processes the components in the partition's
    # order; a share takes every n-th (measure.share_items).
    place = {variable: index for index, variable in enumerate(every)}

    def in_order(rows):
        return sorted(rows, key=lambda row: place.get(row["variable"], len(place)))

    components = in_order(
        row for guard in guards for row in guard.get("components") or []
    )
    _each_once(
        "component",
        "checked",
        every,
        [row["variable"] for row in components],
        problems,
    )
    double_counts = in_order(
        row for guard in guards for row in guard.get("double_counts") or []
    )
    seen = set()
    for row in double_counts:
        if row["variable"] in seen:
            problems.append(f"the double count {row['variable']} is checked twice")
        seen.add(row["variable"])
    # Every share lists the heads and model totals the check could not read
    # first, the same in each, then the components it raised that are not
    # finite at baseline. One check of the whole lists each once: the first,
    # then the components in the partition's order.
    listed = [guard.get("not_finite_at_baseline") or [] for guard in guards]
    variables = [{item["variable"] for item in items} for items in listed]
    in_every = set.intersection(*variables) if variables else set()
    first, raised = {}, {}
    for items in listed:
        for item in items:
            found = first if item["variable"] in in_every else raised
            earlier = found.setdefault(item["variable"], item)
            if earlier != item:
                problems.append(
                    "the counted-once shares disagree on where "
                    f"{item['variable']} is not finite"
                )
    not_finite = [*first.values(), *in_order(raised.values())]
    merged = copy.deepcopy(guards[0])
    merged.update(
        components=copy.deepcopy(components),
        double_counts=copy.deepcopy(double_counts),
        reset_reproduces_baseline=all(
            guard.get("reset_reproduces_baseline") for guard in guards
        ),
    )
    merged.pop("not_finite_at_baseline", None)
    if not_finite:
        merged["not_finite_at_baseline"] = copy.deepcopy(not_finite)
    return merged


def merge_parts(current_law: Mapping, parts: Sequence[Mapping]) -> dict:
    """One side's result from its current-law part and its shares.

    Raises ``PartsError`` when they are not every part of one measurement.
    """
    problems = []
    if (current_law.get("part") or {}).get("name") != "current-law":
        raise PartsError("the current-law result is not of the current-law part")
    by_part = _shares_by_part(parts, problems)
    present = [share for shares in by_part.values() for share in shares or []]
    _same_measurement(current_law, present, problems)
    if any(shares is None for shares in by_part.values()):
        raise PartsError("; ".join(problems))
    counted_once, reforms = by_part["counted-once"], by_part["reforms"]

    # Recorded in the order of one measurement of the whole: current law
    # over the horizon, the counted-once check, the reforms, then the checks
    # that read them all.
    rec = Recorder()
    rec.metrics = {
        metric["id"]: copy.deepcopy(metric) for metric in current_law["metrics"]
    }
    rec.checks = {
        check["id"]: copy.deepcopy(check)
        for check in current_law["checks"]
        if check["id"] != MODEL_UNCHANGED
    }
    guard = merge_guards(counted_once, problems)
    if guard != GUARD_NOT_REQUESTED:
        record_guard_checks(rec, guard, published=True)
    every_reform = _shares_of(reforms, "reforms", problems)
    outcomes = [outcome for share in reforms for outcome in share["reforms"]]
    _each_once(
        "reform",
        "costed",
        every_reform,
        [outcome["id"] for outcome in outcomes],
        problems,
    )
    for share in reforms:
        for metric in share["metrics"]:
            if metric["id"] in rec.metrics:
                problems.append(f"the figure {metric['id']} comes from two parts")
            rec.metrics[metric["id"]] = copy.deepcopy(metric)
        for check in share["checks"]:
            if check["id"] == MODEL_UNCHANGED:
                continue
            if check["id"] in rec.checks:
                problems.append(f"the check {check['id']} comes from two parts")
            rec.checks[check["id"]] = copy.deepcopy(check)
    if problems:
        raise PartsError("; ".join(problems))
    record_reform_runs(rec, outcomes)
    _finite_metrics_check(rec)
    unchanged = all(model_unchanged(result) for result in [current_law, *present])
    record_model_unchanged(rec, unchanged)

    runtime = copy.deepcopy(current_law["runtime"])
    if not unchanged:
        runtime["policyengine_uk_fingerprint"] = None
    timings = {
        key: value
        for key, value in current_law["timings"].items()
        if key.startswith("year_")
    }
    for key in ("counted_once", "reforms"):
        spent = [share["timings"][key] for share in present if key in share["timings"]]
        if spent:
            timings[key] = round(sum(spent), 2)
    # Time on every runner, not the time from first to last.
    timings["total"] = round(
        sum(result["timings"].get("total", 0) for result in [current_law, *present]),
        2,
    )
    merged = {
        key: copy.deepcopy(value) for key, value in current_law.items() if key != "part"
    }
    merged.update(
        runtime=runtime,
        metrics=list(rec.metrics.values()),
        checks=list(rec.checks.values()),
        guard=guard,
        reforms=copy.deepcopy(outcomes),
        timings=timings,
    )
    return merged
