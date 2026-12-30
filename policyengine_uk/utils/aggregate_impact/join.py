"""Join the aggregate measurements of one checkout, made in parts and shares.

The workflow measures two parts, ``model`` and ``reforms``, each on its own
runners, and each in shares (``measure --part P --share K/N``). ``join``
first combines each part's shares into the result that one measurement of
that part gives, then joins the two parts into the result of one whole
measurement.
"""

import copy
import math

from . import TOOL_SCHEMA
from .measure import (
    Recorder,
    _finite_metrics_check,
    record_guard_checks,
    record_model_unchanged,
    record_reform_runs,
    share_items,
)

COSTINGS = ("reforms", "reform_targets")


def _same_inputs(model, reforms):
    # Paths and kernel versions can differ between machines.
    required = {
        "provenance": (
            "git_sha",
            "tool_sha256",
            "definitions_sha256",
            "spec_sha256",
            "reforms_sha256",
            "metrics_version",
        ),
        "runtime": (
            "policyengine_uk_fingerprint",
            "distributions",
            "distributions_sha256",
            "python",
            "machine",
        ),
        "partition": ("sha256",),
    }
    for section, fields in required.items():
        for field in fields:
            value = model[section].get(field)
            if not value or value != reforms[section].get(field):
                raise ValueError(f"Parts have different or missing {section}.{field}")
    for field in ("local_installs", "policyengine_uk", "policyengine_core", "numpy"):
        if model["runtime"].get(field) != reforms["runtime"].get(field):
            raise ValueError(f"Parts have different runtime.{field}")
    dataset = model["provenance"]["dataset"].get("verified_sha256")
    if not dataset or dataset != reforms["provenance"]["dataset"].get(
        "verified_sha256"
    ):
        raise ValueError("Parts need the same verified dataset hash")
    if model["years"] != reforms["years"]:
        raise ValueError("Parts have different years")
    if {**model["partition"], "source": None} != {
        **reforms["partition"],
        "source": None,
    }:
        raise ValueError("Parts have different fiscal partitions")


def _agree(a, b):
    # Main can hold a NaN that the pull request repairs. finite:metrics judges
    # it. The parts agree as long as both measured one.
    if math.isnan(a) or math.isnan(b):
        return math.isnan(a) and math.isnan(b)
    return math.isclose(a, b, rel_tol=1e-9)


def _metrics(model, reforms):
    """Keep the model's yearly figures after checking both sets agree."""
    yearly = []
    costings = []
    for row in reforms:
        if row["section"] in COSTINGS:
            costings.append(row)
        else:
            yearly.append(row)
    _same_yearly_figures(model, yearly)
    return model + costings


def _same_yearly_figures(model, yearly):
    """Check that two runners measured the same yearly figures."""
    if [m["id"] for m in model] != [m["id"] for m in yearly]:
        raise ValueError("Parts have different yearly metrics")
    for left, right in zip(model, yearly):
        name = left["id"]
        if left.get("suppressed") != right.get("suppressed"):
            raise ValueError(f"Parts suppress different years for {name}")
        a, b = left["values"], right["values"]
        if a.keys() != b.keys() or {**left, "values": b} != right:
            raise ValueError(f"Parts have different years or definitions for {name}")
        for year, value in a.items():
            if value is None and b[year] is None and year in left.get("suppressed", ()):
                continue
            if value is None or b[year] is None or not _agree(value, b[year]):
                raise ValueError(f"Parts disagree on {name} in {year}")


def _merge_checks(checks, others):
    """Add ``others`` to ``checks`` by id, keeping every failing scope."""
    rank = ("skipped", "pass", "warn", "fail")
    for check in others:
        key = check["id"]
        before = checks.get(key)
        if before and before != check:
            check = {
                **before,
                "status": max(before["status"], check["status"], key=rank.index),
                "failing": {**before["failing"], **check["failing"]},
                "details": list(dict.fromkeys(before["details"] + check["details"])),
            }
        checks[key] = copy.deepcopy(check)


def _checks(model, reforms, metrics):
    """Keep guard checks before reform checks and preserve all failing scopes.

    Whether every figure is finite reads the figures of both parts, so it is
    recorded here, as one measurement of the whole records it: after the
    reform costings, or where the counted-once check first recorded a
    variable not finite at baseline against it.
    """
    rec = Recorder()
    rec.checks = {c["id"]: copy.deepcopy(c) for c in model}
    _merge_checks(rec.checks, reforms)
    rec.metrics = {m["id"]: m for m in metrics}
    _finite_metrics_check(rec)
    rec.checks["model:unchanged"] = rec.checks.pop("model:unchanged")
    return list(rec.checks.values())


def _share_numbers(result):
    """A result's share ``(k, n)``; a result with none is a whole part."""
    share = result.get("share") or {"k": 1, "n": 1}
    return share.get("k"), share.get("n")


def _part_and_share(name, result):
    k, n = _share_numbers(result)
    return f"{name} part" if n == 1 else f"{name} part, share {k} of {n}"


def _in_share_order(name, results, label, errors):
    """The results of a part's shares, ordered 1 to n, or None."""
    found = {}
    for result in results:
        k, n = _share_numbers(result)
        if not (type(k) is int and type(n) is int and 1 <= k <= n):
            errors.append(f"A {name} part for {label} has no share k of n")
            return None
        if (k, n) in found:
            errors.append(f"Duplicate {name} share {k} of {n} for {label}")
            return None
        found[k, n] = result
    counts = sorted({n for _, n in found})
    if len(counts) != 1:
        errors.append(
            f"The {name} shares for {label} are of different counts: "
            + ", ".join(map(str, counts))
        )
        return None
    (n,) = counts
    missing = [str(k) for k in range(1, n + 1) if (k, n) not in found]
    if missing:
        errors.append(
            f"Missing {name} share{'s' if len(missing) > 1 else ''} "
            f"{', '.join(missing)} of {n} for {label}"
        )
        return None
    return [found[k, n] for k in range(1, n + 1)]


def _recorder(result):
    """A Recorder holding a result's figures and checks, to record more."""
    rec = Recorder()
    rec.metrics = {m["id"]: copy.deepcopy(m) for m in result["metrics"]}
    rec.checks = {c["id"]: copy.deepcopy(c) for c in result["checks"]}
    return rec


def _merge_guards(guards, every):
    """The published counted-once result of one check of every component,
    from the published results of its shares (``publishable_guard``).

    One check of the whole processes the components in the partition's
    order, and a share takes every n-th (``measure.share_items``), so the
    rows go back into that order.
    """
    if any(guard.get("status") != "ran" for guard in guards):
        if any(guard != guards[0] for guard in guards):
            raise ValueError("The model shares' counted-once checks did not all run")
        return copy.deepcopy(guards[0])
    for key in ("year", "tolerance"):
        if any(guard.get(key) != guards[0].get(key) for guard in guards):
            raise ValueError(f"The model shares checked with different {key}s")
    place = {variable: index for index, variable in enumerate(every)}

    def in_order(rows):
        return sorted(rows, key=lambda row: place.get(row["variable"], len(place)))

    components = in_order(row for guard in guards for row in guard["components"])
    double_counts = in_order(
        row for guard in guards for row in guard.get("double_counts") or []
    )
    named = [row["variable"] for row in double_counts]
    if len(set(named)) != len(named):
        raise ValueError("Two model shares checked the same double count")
    # Each share lists the heads and model totals the check could not read
    # first, the same in each, then the components it raised that are not
    # finite at baseline. One check of the whole lists each once: the first,
    # then the components in the partition's order.
    listed = [guard.get("not_finite_at_baseline") or [] for guard in guards]
    in_every = set.intersection(
        *({item["variable"] for item in items} for items in listed)
    )
    first, raised = {}, {}
    for items in listed:
        for item in items:
            found = first if item["variable"] in in_every else raised
            if found.setdefault(item["variable"], item) != item:
                raise ValueError(
                    "The model shares disagree on where "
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


def _combine(name, shares):
    """One part's result from the results of its shares, in share order.

    Equal to what one measurement of the part gives, apart from its timings:
    the shares leave out the checks that read the whole part, and those are
    recorded here, in the same order.
    """
    first = shares[0]
    if len(shares) == 1:
        return first
    n = len(shares)
    for k, other in enumerate(shares[1:], start=2):
        try:
            _same_inputs(first, other)
        except ValueError as error:
            raise ValueError(f"{name} share {k} of {n}: {error}") from None
    every = first["share"]["of"]
    for k, share in enumerate(shares, start=1):
        if share["share"]["of"] != every:
            raise ValueError(f"The {name} shares divide different lists")
        items = share_items(name, every, (k, n))
        if share["share"]["items"] != items:
            raise ValueError(f"{name} share {k} of {n} measured other items")
        if name == "model" and share["guard"].get("status") == "ran":
            measured = [row["variable"] for row in share["guard"]["components"]]
        elif name == "reforms":
            measured = [outcome["id"] for outcome in share["reforms"]]
        else:
            measured = items
        if measured != items:
            raise ValueError(f"{name} share {k} of {n} measured other items")

    rec = _recorder(first)
    yearly = [m for m in first["metrics"] if m["section"] not in COSTINGS]
    for k, other in enumerate(shares[1:], start=2):
        if name == "model" and other["metrics"]:
            raise ValueError(f"model share {k} of {n} measured figures")
        if name == "reforms":
            _same_yearly_figures(
                yearly, [m for m in other["metrics"] if m["section"] not in COSTINGS]
            )
        for metric in other["metrics"]:
            if metric["section"] in COSTINGS:
                if metric["id"] in rec.metrics:
                    raise ValueError(f"Two reforms shares give {metric['id']}")
                rec.metrics[metric["id"]] = copy.deepcopy(metric)
        _merge_checks(rec.checks, other["checks"])

    # In the order one measurement of the part records them.
    guard = first["guard"]
    outcomes = [outcome for share in shares for outcome in share["reforms"]]
    if name == "model":
        guard = _merge_guards([share["guard"] for share in shares], every)
        record_guard_checks(rec, guard, published=True)
    record_reform_runs(rec, outcomes)
    # _same_inputs found the same model fingerprint in every share, and a
    # share whose model changed while it was measured has none.
    record_model_unchanged(rec, True)

    timings = {k: v for k, v in first["timings"].items() if k.startswith("year_")}
    for key in ("counted_once", "reforms", "total"):
        spent = [share["timings"][key] for share in shares if key in share["timings"]]
        if spent:
            # Time on every runner, not the time from first to last.
            timings[key] = round(sum(spent), 2)
    result = copy.deepcopy(first)
    result.update(
        share={"k": 1, "n": 1, "of": every, "items": every},
        metrics=list(rec.metrics.values()),
        checks=list(rec.checks.values()),
        guard=copy.deepcopy(guard),
        reforms=copy.deepcopy(outcomes),
        timings=timings,
    )
    return result


def _as_list(results):
    if results is None:
        return []
    if isinstance(results, dict):
        return [results]
    return [result for result in results if result]


def join(model, reforms, *, label):
    """Return a whole result or raise an error for the CLI to record.

    ``model`` and ``reforms`` are each a part's result, or the results of its
    shares in any order.
    """
    errors = []
    crashes = []
    shares = {}
    for name, given in (("model", model), ("reforms", reforms)):
        results = _as_list(given)
        if not results:
            errors.append(f"Missing {name} part for {label}")
            continue
        usable = True
        for result in results:
            named = _part_and_share(name, result)
            if result.get("part") != name:
                errors.append(
                    f"Expected {name} part for {label}, got {result.get('part')!r}"
                )
            elif result.get("label") != label or result.get("schema") != TOOL_SCHEMA:
                errors.append(f"Wrong label or schema for {label} {named}")
            elif result["status"] == "crashed":
                # The comment shows only the last line. Keep the traceback too.
                error = (result.get("error") or "").strip() or "no error recorded"
                crashes.append(f"{named}:\n{error}")
                errors.append(f"{named} crashed: {error.splitlines()[-1]}")
            else:
                continue
            usable = False
        if usable:
            shares[name] = _in_share_order(name, results, label, errors)
    if errors:
        raise ValueError("\n".join([*crashes, ". ".join(errors)]))
    every = shares["model"] + shares["reforms"]
    if label == "head" and all(result["status"] == "skipped" for result in every):
        return {k: v for k, v in every[0].items() if k not in ("part", "share")}
    if any(result["status"] != "ok" for result in every):
        raise ValueError(f"Both parts must finish for {label}")
    model = _combine("model", shares["model"])
    reforms = _combine("reforms", shares["reforms"])
    _same_inputs(model, reforms)
    totals = {
        "model": model["timings"]["total"],
        "reforms": reforms["timings"]["total"],
    }
    timings = {
        **{k: v for k, v in model["timings"].items() if k.startswith("year_")},
        "counted_once": model["timings"]["counted_once"],
        "reforms": reforms["timings"]["reforms"],
        "total": round(sum(totals.values()), 2),
        "part_totals": totals,
    }
    result = dict(model)
    del result["part"]
    result.pop("share", None)
    metrics = _metrics(model["metrics"], reforms["metrics"])
    result.update(
        metrics=metrics,
        checks=_checks(model["checks"], reforms["checks"], metrics),
        reforms=reforms["reforms"],
        timings=timings,
    )
    return result
