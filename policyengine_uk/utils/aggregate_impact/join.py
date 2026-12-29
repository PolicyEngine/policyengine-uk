"""Join the two aggregate measurements of one checkout."""

import math

from . import TOOL_SCHEMA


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
        if row["section"] in ("reforms", "reform_targets"):
            costings.append(row)
        else:
            yearly.append(row)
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
    return model + costings


def _checks(model, reforms):
    """Keep guard checks before reform checks and preserve all failing scopes."""
    checks = {c["id"]: c for c in model}
    rank = ("skipped", "pass", "warn", "fail")
    for check in reforms:
        key = check["id"]
        before = checks.get(key)
        if before and before != check:
            check = {
                **before,
                "status": max(before["status"], check["status"], key=rank.index),
                "failing": {**before["failing"], **check["failing"]},
                "details": list(dict.fromkeys(before["details"] + check["details"])),
            }
        checks[key] = check
    # In a whole run these checks come last, unless the guard already
    # recorded a non-finite baseline against finite:metrics.
    if not any(
        scope.startswith("counted_once:")
        for scope in checks["finite:metrics"]["failing"]
    ):
        checks["finite:metrics"] = checks.pop("finite:metrics")
    checks["model:unchanged"] = checks.pop("model:unchanged")
    return list(checks.values())


def join(model, reforms, *, label):
    """Return a whole result or raise an error for the CLI to record."""
    errors = []
    crashes = []
    for name, result in (("model", model), ("reforms", reforms)):
        if not result:
            errors.append(f"Missing {name} part for {label}")
        elif result.get("part") != name:
            errors.append(
                f"Expected {name} part for {label}, got {result.get('part')!r}"
            )
        elif result.get("label") != label or result.get("schema") != TOOL_SCHEMA:
            errors.append(f"Wrong label or schema for {label} {name} part")
        elif result["status"] == "crashed":
            # The comment shows only the last line. Keep the traceback too.
            error = (result.get("error") or "").strip() or "no error recorded"
            crashes.append(f"{name} part:\n{error}")
            errors.append(f"{name} part crashed: {error.splitlines()[-1]}")
    if errors:
        raise ValueError("\n".join([*crashes, ". ".join(errors)]))
    if label == "head" and model["status"] == reforms["status"] == "skipped":
        return {k: v for k, v in model.items() if k != "part"}
    if model["status"] != "ok" or reforms["status"] != "ok":
        raise ValueError(f"Both parts must finish for {label}")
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
    result.update(
        metrics=_metrics(model["metrics"], reforms["metrics"]),
        checks=_checks(model["checks"], reforms["checks"]),
        reforms=reforms["reforms"],
        timings=timings,
    )
    return result
