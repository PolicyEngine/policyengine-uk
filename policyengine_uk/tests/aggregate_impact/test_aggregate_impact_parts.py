"""Split measurements must give the same public report as a whole run."""

import json
import math

import numpy as np
import pytest
from test_aggregate_impact_guard import FakeSim

import policyengine_uk
from policyengine_uk.utils.aggregate_impact import __main__ as cli
from policyengine_uk.utils.aggregate_impact import measure
from policyengine_uk.utils.aggregate_impact.compare import compare
from policyengine_uk.utils.aggregate_impact.join import join
from policyengine_uk.utils.aggregate_impact.spec import load_spec


def _simulation(dataset, reform, head):
    """One taxpayer in 2025, ten in each decile in 2026."""
    n = 100
    weights = np.ones(n)
    bonus = np.where(np.arange(n) < 9, 0, 20) if head else 0
    sim = FakeSim(
        {
            "person_weight": lambda f: weights,
            "benunit_weight": lambda f: weights,
            "household_count_people": lambda f: weights,
            "household_id": lambda f: np.arange(n),
            "household_income_decile": lambda f: np.repeat(np.arange(1, 11), 10),
            "tax_a": lambda f: f("x") * (3 if reform else 2),
            "gov_tax": lambda f: f("tax_a"),
            "gov_spending": lambda f: np.zeros(n),
            "gov_balance": lambda f: f("gov_tax") - f("gov_spending"),
            "household_net_income": lambda f: 1000 * weights + bonus,
        },
        {"x": weights},
        weights,
    )
    sim.set_input("household_weight", 2025, weights)
    sim.set_input("x", 2025, np.arange(n) == 0)
    sim.tax_benefit_system.parameters = None
    sim.dataset = dataset
    return sim


def _run(*args):
    return cli.main([str(arg) for arg in args])


def _read(path):
    return json.loads((path / "result.json").read_text())


@pytest.fixture(scope="module")
def runs(tmp_path_factory):
    """Run the real CLI, guard and reform costing with a tiny model."""
    root = tmp_path_factory.mktemp("parts")
    dataset = root / "survey"
    dataset.write_text("made up")
    spec = root / "spec.yaml"
    spec.write_text("""schema_version: 1
horizon: {first_year: 2025, last_year: 2026}
guard_year: 2026
flags: {decile_relative: {absolute: 0.001}}
""")
    partition = root / "partition.yaml"
    partition.write_text("""schema_version: 1
totals: {gov_tax: {}, gov_spending: {}}
tax_heads:
  - {id: tax_a, label: Tax, variable: tax_a, totals: [gov_tax]}
""")
    reforms = root / "reforms.yaml"
    reforms.write_text("""reforms:
  - name: Raise tax
    parameters: {a: 1}
    responds: {variable: tax_a, direction: up, minimum: 1}
""")
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(
            measure,
            "read_model_lists",
            lambda p: ({"gov_tax": ["tax_a"], "gov_spending": []}, []),
        )
        patch.setattr(measure, "_hbai_lists", lambda: (set(), {"tax_a"}))
        patch.setattr(measure, "model_fingerprint", lambda: "files")
        patch.setattr(
            measure,
            "runtime_identity",
            lambda: {
                "python": "3.13",
                "machine": "arm",
                "policyengine_uk_fingerprint": "files",
                "distributions": ["numpy==1"],
                "distributions_sha256": "packages",
            },
        )
        for side in ("base", "head"):

            def factory(dataset, reform=None):
                return _simulation(dataset, reform, side == "head")

            patch.setattr(policyengine_uk, "Microsimulation", factory)
            for part in ("whole", "model", "reforms"):
                out = root / part / side
                code = _run(
                    "measure",
                    "--label",
                    side,
                    "--git-sha",
                    side,
                    "--dataset-file",
                    dataset,
                    "--spec",
                    spec,
                    "--partition",
                    partition,
                    "--reforms",
                    reforms,
                    "--out",
                    out,
                    *(("--part", part) if part != "whole" else ()),
                )
                assert code == 0, _read(out).get("error")
    return root


def _join(root, side, out, *extra):
    return _run(
        "join",
        "--label",
        side,
        "--model",
        root / "model" / side,
        "--reforms",
        root / "reforms" / side,
        "--out",
        out,
        *extra,
    )


def _summary(root, spec, out, *extra):
    assert (
        _run(
            "compare",
            "--base",
            root / "base",
            "--head",
            root / "head",
            "--spec",
            spec,
            "--summary",
            out,
            *extra,
        )
        == 0
    )
    summary = json.loads(out.read_text())
    for side in ("base", "head"):
        del summary[side]["timings"]
    return summary


def test_join_matches_the_whole_run_including_deciles(runs, tmp_path):
    for side in ("base", "head"):
        whole = _read(runs / "whole" / side)
        model = _read(runs / "model" / side)
        reforms = _read(runs / "reforms" / side)
        assert model["part"] == "model" and reforms["part"] == "reforms"
        for key in ("definitions_sha256", "reforms_sha256", "metrics_version"):
            assert (
                model["provenance"][key]
                == reforms["provenance"][key]
                == whole["provenance"][key]
            )
        assert model["reforms"] == [] and "reforms" not in model["timings"]
        assert model["guard"]["status"] == "ran"
        assert (
            reforms["guard"]["status"] == "skipped"
            and "counted_once" not in reforms["timings"]
        )
        for part in (model, reforms):
            checks = {c["id"] for c in part["checks"]}
            assert ("determinism:rebuilt_baseline" in checks) == (part is reforms)
            assert ("counted_once:tax_a" in checks) == (part is model)
            # It reads the figures of both parts, so join records it.
            assert "finite:metrics" not in checks
        assert _join(runs, side, tmp_path / side) == 0
        joined = _read(tmp_path / side)
        del whole["timings"]
        timings = joined.pop("timings")
        assert joined == whole
        totals = {p["part"]: p["timings"]["total"] for p in (model, reforms)}
        assert timings == {
            "year_2025": model["timings"]["year_2025"],
            "year_2026": model["timings"]["year_2026"],
            "counted_once": model["timings"]["counted_once"],
            "reforms": reforms["timings"]["reforms"],
            "part_totals": totals,
            "total": round(sum(totals.values()), 2),
        }
        metrics = {m["id"]: m for m in joined["metrics"]}
        assert metrics["receipts.tax_a"]["suppressed"] == ["2025"]
        costing = metrics["reforms.raise_tax"]
        assert costing["values"] == {"2025": None, "2026": 100}
        assert (
            costing["withheld_because"]["2025"][0]["condition"]
            == "suppressed_component_changed"
        )

    deciles = tmp_path / "deciles.json"
    assert (
        _run(
            "deciles",
            "--base",
            runs / "model/base",
            "--head",
            runs / "model/head",
            "--out",
            deciles,
        )
        == 0
    )
    spec = runs / "spec.yaml"
    whole = _summary(runs / "whole", spec, tmp_path / "whole.json")
    joined = _summary(tmp_path, spec, tmp_path / "joined.json", "--deciles", deciles)
    assert joined == whole
    assert json.loads(deciles.read_text()) == {
        key: whole[key] for key in ("deciles", "decile_notes")
    }
    assert "2025" not in joined["deciles"] and "withheld" in joined["decile_notes"][0]
    assert joined["deciles"]["2026"][0]["suppressed"]
    assert joined["deciles"]["2026"][1]["mean_change"] == 20
    assert joined["decile_flags"]


def test_only_model_keeps_household_detail_in_split_runs(runs):
    for side in ("base", "head"):
        assert (runs / "model" / side / "private/households.npz").is_file()
        assert [p.name for p in (runs / "reforms" / side).iterdir()] == ["result.json"]


@pytest.fixture
def parts(runs):
    return {part: _read(runs / part / "head") for part in ("model", "reforms")}


def _failed_join(tmp_path, parts, *extra):
    for name, result in parts.items():
        measure.write_result(tmp_path / name / "head", result)
    out = tmp_path / "joined"
    assert _join(tmp_path, "head", out, *extra) == 1
    failed = _read(out)
    assert failed["status"] == "crashed"
    summary = compare(None, failed, load_spec(), require_base=False)
    assert summary["status"] == "fail"
    return failed["error"]


@pytest.mark.parametrize("part", ["model", "reforms"])
def test_missing_wrong_or_duplicate_part_is_a_crash(parts, tmp_path, part):
    assert f"Missing {part}" in _failed_join(
        tmp_path / "missing", {k: v for k, v in parts.items() if k != part}
    )
    # A second directory is another share; the same one twice is a duplicate.
    duplicate = tmp_path / "duplicate"
    assert f"Duplicate {part}" in _failed_join(
        duplicate, parts, "--" + part, duplicate / part / "head"
    )
    parts[part]["part"] = "reforms" if part == "model" else "model"
    assert f"Expected {part}" in _failed_join(tmp_path / "wrong", parts)


@pytest.mark.parametrize("part", ["model", "reforms"])
def test_a_crash_keeps_the_part_and_error(parts, tmp_path, part, monkeypatch):
    def crash():
        raise ValueError("broken")

    monkeypatch.setattr(measure, "model_fingerprint", crash)
    out = tmp_path / "failed"
    assert _run("measure", "--label", "head", "--part", part, "--out", out) == 1
    parts[part] = _read(out)
    message = parts[part]["error"]
    assert "ValueError: broken" in message
    error = _failed_join(tmp_path, parts)
    assert message in error and f"{part} part" in error.splitlines()[-1]


def test_both_crashes_reach_the_report(parts, tmp_path):
    for part, result in parts.items():
        result.update(status="crashed", error=f"Traceback for {part}\nFailed in {part}")
    error = _failed_join(tmp_path, parts)
    for part in parts:
        assert f"Traceback for {part}" in error
        assert f"{part} part crashed: Failed in {part}" in error.splitlines()[-1]


@pytest.mark.parametrize("part", ["model", "reforms"])
def test_one_skipped_head_cannot_hide_a_missing_part(parts, tmp_path, part):
    parts[part]["status"] = "skipped"
    _failed_join(tmp_path / "missing", {part: parts[part]})
    _failed_join(tmp_path / "inconsistent", parts)


@pytest.mark.parametrize(
    "field",
    [
        "label",
        "schema",
        "years",
        "provenance.git_sha",
        "provenance.dataset.verified_sha256",
        "provenance.tool_sha256",
        "provenance.definitions_sha256",
        "provenance.metrics_version",
        "provenance.spec_sha256",
        "provenance.reforms_sha256",
        "partition.sha256",
        "runtime.policyengine_uk_fingerprint",
        "runtime.distributions",
        "runtime.distributions_sha256",
        "runtime.python",
        "runtime.machine",
        "runtime.local_installs",
    ],
)
def test_parts_must_identify_the_same_run(parts, tmp_path, field):
    *path, key = field.split(".")
    item = parts["reforms"]
    for step in path:
        item = item[step]
    item[key] = "different"
    error = _failed_join(tmp_path, parts)
    assert ("dataset" if key == "verified_sha256" else key) in error


@pytest.mark.parametrize(
    "problem",
    [
        "missing metric",
        "missing year",
        "amount",
        "zero",
        "nan",
        "suppression",
        "excludes",
    ],
)
def test_yearly_figures_and_suppression_must_agree(parts, tmp_path, problem):
    rows = parts["reforms"]["metrics"]
    tax = next(row for row in rows if row["id"] == "receipts.tax_a")
    if problem == "missing metric":
        rows.remove(tax)
    elif problem == "missing year":
        del tax["values"]["2026"]
    elif problem == "amount":
        tax["values"]["2026"] *= 1 + 2e-9
    elif problem == "zero":
        next(row for row in rows if row["id"] == "balance.spending")["values"][
            "2026"
        ] = 1e-15
    elif problem == "nan":
        tax["values"]["2026"] = float("nan")
    elif problem == "suppression":
        tax["suppressed"] = []
    else:
        tax["excludes"] = {"2025": {"other": 1}}
    assert "Parts" in _failed_join(tmp_path, parts)


def test_a_figure_that_is_nan_on_both_machines_joins(parts):
    """A NaN on main must not fail the pull request that repairs it."""
    for part in parts.values():
        part["metrics"][0]["values"]["2026"] = float("nan")
    result = join(*parts.values(), label="head")
    assert math.isnan(result["metrics"][0]["values"]["2026"])


def test_rounding_between_machines_is_allowed(parts):
    model, reforms = parts.values()
    model["metrics"][0]["values"]["2026"] = 1_000_000_000
    reforms["metrics"][0]["values"]["2026"] = 999_999_999
    result = join(model, reforms, label="head")
    assert result["metrics"][0] == model["metrics"][0]


def test_two_missing_fingerprints_cannot_match(parts, tmp_path):
    for result in parts.values():
        result["runtime"]["policyengine_uk_fingerprint"] = None
    assert "policyengine_uk_fingerprint" in _failed_join(tmp_path, parts)


@pytest.mark.parametrize("part", ["model", "reforms"])
def test_compare_refuses_partial_results_on_either_side(parts, part):
    spec = load_spec()
    with pytest.raises(ValueError, match="partial base"):
        compare(parts[part], None, spec)
    with pytest.raises(ValueError, match="partial head"):
        compare(None, parts[part], spec)


@pytest.mark.parametrize("failed", [("model",), ("reforms",), ("model", "reforms")])
def test_shared_checks_keep_every_failing_year(parts, failed):
    scopes = {}
    for part, year in zip(failed, ("2025", "2026")):
        check = next(c for c in parts[part]["checks"] if c["id"] == "weights:person")
        scopes[year] = f"invalid in {year}"
        check.update(
            status="fail", details=[scopes[year]], failing={year: scopes[year]}
        )
    joined = join(**parts, label="head")
    [check] = [c for c in joined["checks"] if c["id"] == "weights:person"]
    assert check["status"] == "fail"
    assert check["failing"] == scopes
    assert check["details"] == list(scopes.values())
