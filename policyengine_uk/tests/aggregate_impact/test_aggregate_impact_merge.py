"""Measuring a side in parts, on separate runners, and combining the parts.

The Aggregate impact workflow measures each side's counted-once check and its
standard reforms in shares, one job each, and current law for both sides in
the report job. ``merge`` combines a side's parts into the result one whole
measurement gives. These tests hold the shares to checking every component
and costing every reform exactly once, and the combined result to being the
whole measurement's, apart from its timings, on a small fake simulation whose
formulas are known.
"""

import dataclasses
import json
import shutil
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
import yaml

from policyengine_uk.utils.aggregate_impact import measure as measuring
from policyengine_uk.utils.aggregate_impact.measure import read_result, write_result
from policyengine_uk.utils.aggregate_impact.partition import (
    default_partition_path,
    load_partition,
    parse_partition,
)
from policyengine_uk.utils.aggregate_impact.reforms import load_reforms, parse_reforms
from policyengine_uk.utils.aggregate_impact.spec import load_spec

REPO = Path(__file__).resolve().parents[3]
WORKFLOW = REPO / ".github" / "workflows" / "aggregate-impact.yaml"

HOUSEHOLDS = 24
YEARS = range(2025, 2028)
SPEC = dataclasses.replace(
    load_spec(), first_year=YEARS[0], last_year=YEARS[-1], guard_year=2026
)
FINGERPRINT = "the-measured-model"
PROVENANCE = {
    "git_sha": "0123456789abcdef0123456789abcdef01234567",
    "git_ref": "head",
    "dataset": {"verified_sha256": "the-dataset"},
}
# The model's own component lists, which the closure check reads by name.
GOV_TAX = ["tax_a", "tax_b", "tax_e", "tax_f"]
GOV_SPENDING = ["ben_c", "ben_d", "ben_g"]


class FakeHolder:
    def __init__(self, simulation, variable):
        self.simulation, self.variable = simulation, variable

    def get_known_periods(self):
        return [
            period for (name, period) in self.simulation.inputs if name == self.variable
        ]

    def get_array(self, period):
        return self.simulation.inputs[(self.variable, str(period))]


class Definitions(dict):
    """Every variable a money variable of households, unless listed."""

    def __missing__(self, name):
        return definition()


def definition(value_type=float):
    return SimpleNamespace(
        entity=SimpleNamespace(key="household"),
        definition_period="year",
        value_type=value_type,
    )


class FakeSimulation:
    """Households only; formulas read each other by name.

    ``tax_a`` contains ``tax_f``, a declared double count that is not finite
    in one household, and moves with ``tax_b``, which the counted-once check
    fails. ``tax_e`` is held by three households, too few to publish.
    ``ben_g`` is not a money variable, so the check skips it.
    """

    def __init__(self, rate=0.1, small_amount=7.0):
        household = np.arange(HOUSEHOLDS)
        self.inputs = {}
        for year in YEARS:
            growth = 1.02 ** (year - YEARS[0])
            self.inputs[("income", str(year))] = (
                np.linspace(0, 50_000, HOUSEHOLDS) * growth
            )
            self.inputs[("tax_e", str(year))] = np.where(
                household < 3, small_amount, 0.0
            )
        self.cache = {}
        self.formulas = {
            "tax_f": lambda read: np.where(
                household == 1, np.nan, 0.01 * read("income")
            ),
            "tax_b": lambda read: 0.02 * read("income"),
            "tax_a": lambda read: (
                rate * read("income") + read("tax_f") + 0.5 * read("tax_b")
            ),
            "gov_tax": lambda read: (
                read("tax_a") + read("tax_b") + read("tax_e") + read("tax_f")
            ),
            "ben_c": lambda read: np.maximum(0, 3_000 - 0.1 * read("income")),
            "ben_d": lambda read: np.maximum(0, 500 - 0.5 * read("ben_c")),
            "ben_g": lambda read: 0 * read("income"),
            "gov_spending": lambda read: read("ben_c") + read("ben_d") + read("ben_g"),
            "gov_balance": lambda read: read("gov_tax") - read("gov_spending"),
            "household_tax": lambda read: read("gov_tax"),
            "household_benefits": lambda read: read("gov_spending"),
            "household_market_income": lambda read: read("income"),
            "household_net_income": lambda read: (
                read("income") - read("gov_tax") + read("gov_spending")
            ),
            "hbai_household_net_income": lambda read: read("household_net_income"),
            "household_count_people": lambda read: 1.0 + household % 3,
        }
        names = set(self.formulas) | {"income", "tax_e"}
        self.tax_benefit_system = SimpleNamespace(
            variables=Definitions(
                {name: definition(int if name == "ben_g" else float) for name in names}
            ),
            parameters=SimpleNamespace(),
        )

    def calculate(self, variable, period, use_weights=False, map_to=None):
        if variable.endswith("_weight"):
            return np.ones(HOUSEHOLDS)
        if variable == "household_id":
            return np.arange(HOUSEHOLDS)
        key = (variable, str(period))
        if key in self.inputs:
            return self.inputs[key]
        if key not in self.cache:
            formula = self.formulas.get(variable)
            values = (
                np.zeros(HOUSEHOLDS)
                if formula is None
                else formula(lambda name: self.calculate(name, period))
            )
            self.cache[key] = np.asarray(values, dtype=float)
        return self.cache[key]

    def map_result(self, values, source, target):
        assert source == target == "household"
        return values

    def set_input(self, variable, period, values):
        values = np.asarray(values, dtype=float)
        # As policyengine-core's Holder does: it refuses NaN.
        if np.isnan(values).any():
            raise ValueError(f"{variable}: an input cannot hold NaN")
        self.inputs[(variable, str(period))] = values

    def delete_arrays(self, variable, period=None):
        for store in (self.inputs, self.cache):
            for key in [key for key in store if key[0] == variable]:
                del store[key]

    def get_holder(self, variable):
        return FakeHolder(self, variable)

    def _invalidate_all_caches(self):
        self.cache = {}


def build_reformed(reform=None):
    reform = reform or {}
    if "fake.broken" in reform:
        raise RuntimeError("this reform cannot be built")
    return FakeSimulation(
        rate=reform.get("fake.rate", 0.1), small_amount=reform.get("fake.small", 7.0)
    )


def head(variable, total, **extra):
    return {
        "id": variable,
        "label": variable.replace("_", " "),
        "variable": variable,
        "totals": [total],
        "entity": "household",
        **extra,
    }


PARTITION = parse_partition(
    {
        "schema_version": 1,
        "totals": {
            "gov_tax": {"kind": "tax", "module": __name__, "list": "GOV_TAX"},
            "gov_spending": {
                "kind": "spending",
                "module": __name__,
                "list": "GOV_SPENDING",
            },
        },
        "tax_heads": [
            head("tax_a", "gov_tax"),
            head("tax_b", "gov_tax"),
            head("tax_e", "gov_tax"),
        ],
        "spending_heads": [
            head("ben_c", "gov_spending"),
            head("ben_d", "gov_spending", reads=[{"head": "ben_c"}]),
            head("ben_g", "gov_spending"),
        ],
        "model_double_counts": [
            {"variable": "tax_f", "contained_in": "tax_a", "totals": ["gov_tax"]}
        ],
    }
)
REFORMS = parse_reforms(
    {
        "reforms": [
            {
                "id": "raise_a",
                "name": "Raise tax a",
                "parameters": {"fake.rate": 0.2},
                "responds": {"variable": "tax_a", "direction": "up", "minimum": 1.0},
            },
            {
                "id": "cut_a",
                "name": "Cut tax a",
                "parameters": {"fake.rate": 0.05},
                "responds": {"variable": "tax_a", "direction": "up", "minimum": 1.0},
            },
            {"id": "small_e", "name": "Raise tax e", "parameters": {"fake.small": 9.0}},
            {"id": "broken", "name": "Broken", "parameters": {"fake.broken": 1}},
            {"id": "same", "name": "Same", "parameters": {"fake.rate": 0.1}},
        ]
    }
)


@pytest.fixture(autouse=True)
def fixed_runtime(monkeypatch):
    """The same runtime for every part, without hashing the installed model."""
    monkeypatch.setattr(
        measuring,
        "runtime_identity",
        lambda: {
            "python": "3.13",
            "policyengine_uk_fingerprint": FINGERPRINT,
            "distributions_sha256": "the-environment",
        },
    )


def measured(part="all", share=(1, 1), label="head"):
    return measuring.measure(
        FakeSimulation(),
        build_reformed,
        PARTITION,
        SPEC,
        label=label,
        reforms=REFORMS,
        provenance=PROVENANCE,
        fingerprint_at_start=FINGERPRINT,
        part=part,
        share=share,
    )


def measure_in_parts(tmp_path, counted_once_shares, reform_shares, label="head"):
    """Each part's result.json, written as the part jobs write them.

    Returns the current-law directory and one directory per share.
    """
    current_law = tmp_path / "measured" / label
    write_result(current_law, *measured("current-law", label=label))
    shares = []
    for part, count in (
        ("counted-once", counted_once_shares),
        ("reforms", reform_shares),
    ):
        for k in range(1, count + 1):
            directory = tmp_path / "parts" / f"aggregate-impact-part-{label}-{part}-{k}"
            write_result(directory, *measured(part, (k, count), label=label))
            shares.append(directory)
    return current_law, shares


def merge(current_law, shares, out=None):
    from policyengine_uk.utils.aggregate_impact.__main__ import main

    return main(
        [
            "merge",
            "--current-law",
            str(current_law),
            "--parts",
            *map(str, shares),
            "--out",
            str(out or current_law),
        ]
    )


def without_timings(result):
    """The result as its file holds it, timings aside; NaN reads as NaN."""
    return json.dumps(
        {key: value for key, value in result.items() if key != "timings"},
        sort_keys=True,
        allow_nan=True,
    )


@pytest.mark.parametrize(
    "counted_once_shares, reform_shares", [(1, 1), (2, 3), (3, 2), (7, 5)]
)
def test_merged_parts_equal_one_measurement(
    tmp_path, counted_once_shares, reform_shares
):
    whole_result, whole_households = measured()
    write_result(tmp_path / "whole", whole_result, whole_households)
    whole, households = read_result(tmp_path / "whole")
    current_law, shares = measure_in_parts(tmp_path, counted_once_shares, reform_shares)

    assert merge(current_law, shares) == 0
    combined, combined_households = read_result(current_law)

    assert combined["status"] == "ok", combined.get("error")
    assert "part" not in combined
    assert without_timings(combined) == without_timings(whole)
    assert set(combined["timings"]) == set(whole["timings"])
    assert combined_households.keys() == households.keys()
    for year, columns in households.items():
        assert combined_households[year].keys() == columns.keys()
        for name, values in columns.items():
            # NaN equals NaN here, and text columns compare as text.
            np.testing.assert_array_equal(
                combined_households[year][name], values, err_msg=f"{year} {name}"
            )


def test_the_parts_cover_the_paths_that_merging_must_keep(tmp_path):
    """The fake measurement reaches what a combination could get wrong: a
    failing and a skipped component, a declared double count, a variable not
    finite at baseline, a figure too small to publish, a reform that fails to
    respond and one that does not run."""
    result, _ = measured()
    rows = {row["variable"]: row for row in result["guard"]["components"]}
    assert rows["tax_b"]["status"] == "fail"
    assert rows["ben_g"]["status"] == "skipped"
    assert [row["variable"] for row in result["guard"]["double_counts"]] == ["tax_f"]
    assert {item["variable"] for item in result["guard"]["not_finite_at_baseline"]} >= {
        "tax_a",
        "tax_f",
    }
    assert rows["tax_e"]["units"] is None
    checks = {check["id"]: check for check in result["checks"]}
    assert checks["responsive:cut_a"]["status"] == "fail"
    assert checks["reform_runs:broken"]["status"] == "fail"
    assert checks["finite:metrics"]["status"] == "fail"
    assert any(
        scope.startswith("counted_once:")
        for scope in checks["finite:metrics"]["failing"]
    )


def test_a_share_keeps_no_household_detail(tmp_path):
    for part, share in (("counted-once", (1, 2)), ("reforms", (2, 2))):
        result, households = measured(part, share)
        assert households == {}
        write_result(tmp_path / part, result, households)
        assert sorted(p.name for p in (tmp_path / part).iterdir()) == ["result.json"]
    _, households = measured("current-law")
    assert households


def test_counted_once_shares_take_every_nth_component_and_reform_shares_runs():
    """The counted-once check's cost per component comes in runs (the
    benefits with many recipients sit together in the partition), so its
    shares take every n-th component. The reforms' costs are even, so their
    shares are consecutive."""
    from policyengine_uk.utils.aggregate_impact.measure import share_items

    letters = list("abcdefg")
    assert [share_items("counted-once", letters, (k, 3)) for k in (1, 2, 3)] == [
        ["a", "d", "g"],
        ["b", "e"],
        ["c", "f"],
    ]
    assert [share_items("reforms", letters, (k, 3)) for k in (1, 2, 3)] == [
        ["a", "b"],
        ["c", "d"],
        ["e", "f", "g"],
    ]


def test_each_part_records_what_it_measured():
    counted_once, _ = measured("counted-once", (2, 3))
    components = PARTITION.component_variables()
    assert counted_once["part"] == {
        "name": "counted-once",
        "share": [2, 3],
        "of": components,
        "items": components[1::3],
    }
    assert [row["variable"] for row in counted_once["guard"]["components"]] == (
        components[1::3]
    )
    reforms, _ = measured("reforms", (1, 2))
    assert reforms["part"]["items"] == ["raise_a", "cut_a"]
    assert [outcome["id"] for outcome in reforms["reforms"]] == ["raise_a", "cut_a"]
    current_law, _ = measured("current-law")
    assert current_law["part"] == {"name": "current-law", "share": [1, 1]}
    assert current_law["reforms"] == []


@pytest.mark.parametrize(
    "part, share",
    [
        ("all", (1, 2)),
        ("current-law", (2, 2)),
        ("reforms", (0, 2)),
        ("reforms", (3, 2)),
    ],
)
def test_only_the_long_parts_are_measured_in_shares(part, share):
    with pytest.raises(ValueError, match="share"):
        measured(part, share)


def test_a_missing_part_makes_the_side_a_crash(tmp_path):
    from policyengine_uk.utils.aggregate_impact.compare import compare

    current_law, shares = measure_in_parts(tmp_path, 2, 2)
    missing = [s for s in shares if not s.name.endswith("counted-once-2")]

    assert merge(current_law, missing) == 1
    crashed, _ = read_result(current_law)
    assert crashed["status"] == "crashed"
    assert crashed["label"] == "head"
    assert "counted-once share 2 of 2 has no result" in crashed["error"]
    summary = compare(None, crashed, SPEC, require_base=False)
    assert summary["status"] == "fail"
    assert any(
        "The head measurement crashed: " in failure
        and "counted-once share 2 of 2 has no result" in failure
        for failure in summary["failures"]
    )


def test_a_crashed_part_makes_the_side_a_crash(tmp_path):
    current_law, shares = measure_in_parts(tmp_path, 2, 2)
    crashed_share = next(s for s in shares if s.name.endswith("reforms-1"))
    crash = {
        "schema": "policyengine-uk-aggregate-impact/1",
        "status": "crashed",
        "label": "head",
        "part": {"name": "reforms", "share": [1, 2]},
        "error": "Traceback (most recent call last):\nMemoryError: out of memory",
    }
    write_result(crashed_share, crash)

    assert merge(current_law, shares) == 1
    result, _ = read_result(current_law)
    assert result["status"] == "crashed"
    assert (
        "reforms share 1 of 2 crashed: MemoryError: out of memory" in (result["error"])
    )


def test_an_unreadable_part_makes_the_side_a_crash(tmp_path):
    """A part job stopped while it wrote its result leaves a result.json that
    is not JSON: the side is a crash, never its current law alone."""
    current_law, shares = measure_in_parts(tmp_path, 2, 2)
    truncated = next(s for s in shares if s.name.endswith("reforms-2"))
    text = (truncated / "result.json").read_text()
    (truncated / "result.json").write_text(text[: len(text) // 2])

    assert merge(current_law, shares) == 1
    result, _ = read_result(current_law)
    assert result["status"] == "crashed"
    assert "aggregate-impact-part-head-reforms-2 cannot be read" in result["error"]


@pytest.mark.parametrize(
    "change, problem",
    [
        (
            lambda r: r["provenance"]["dataset"].update(verified_sha256="other"),
            "different provenance",
        ),
        (
            lambda r: r["runtime"].update(policyengine_uk_fingerprint="another-model"),
            "different model",
        ),
        (lambda r: r.update(label="base"), "label"),
        (
            lambda r: r["guard"]["components"].append(r["guard"]["components"][0]),
            "twice",
        ),
    ],
)
def test_parts_of_different_measurements_are_not_combined(tmp_path, change, problem):
    current_law, shares = measure_in_parts(tmp_path, 2, 2)
    changed = next(s for s in shares if s.name.endswith("counted-once-2"))
    result, _ = read_result(changed)
    change(result)
    write_result(changed, result)

    assert merge(current_law, shares) == 1
    combined, _ = read_result(current_law)
    assert combined["status"] == "crashed"
    assert problem in combined["error"]


def test_a_part_whose_model_changed_leaves_the_side_with_no_fingerprint(tmp_path):
    current_law, shares = measure_in_parts(tmp_path, 2, 2)
    changed = next(s for s in shares if s.name.endswith("reforms-2"))
    result, _ = read_result(changed)
    unchanged = next(c for c in result["checks"] if c["id"] == "model:unchanged")
    unchanged.update(status="fail", failing={"": "changed"})
    result["runtime"]["policyengine_uk_fingerprint"] = None
    write_result(changed, result)

    assert merge(current_law, shares) == 0
    combined, _ = read_result(current_law)
    checks = {check["id"]: check for check in combined["checks"]}
    assert checks["model:unchanged"]["status"] == "fail"
    assert combined["runtime"]["policyengine_uk_fingerprint"] is None


def test_a_side_that_was_not_measured_is_left_as_it_is(tmp_path):
    skipped = {
        "schema": "policyengine-uk-aggregate-impact/1",
        "status": "skipped",
        "reason": "Dependabot runs have no access to the certified dataset",
    }
    write_result(tmp_path / "head", skipped)

    assert merge(tmp_path / "head", []) == 0
    assert read_result(tmp_path / "head")[0] == skipped


def test_the_shares_check_each_component_once():
    """The workflow's shares check each of the shipped partition's components,
    and cost each standard reform, exactly once."""
    if not WORKFLOW.exists():
        pytest.skip("the .github folder is not part of an installed package")
    from policyengine_uk.utils.aggregate_impact.measure import share_items

    workflow = yaml.safe_load(WORKFLOW.read_text())
    matrix = workflow["jobs"]["parts"]["strategy"]["matrix"]
    assert matrix["side"] == ["base", "head"]
    every = {
        "counted-once": load_partition(default_partition_path()).component_variables(),
        "reforms": [reform.id for reform in load_reforms()],
    }
    assert every["counted-once"] and every["reforms"]
    for part, items in every.items():
        shares = [entry for entry in matrix["part"] if entry["name"] == part]
        counts = {entry["n"] for entry in shares}
        assert len(counts) == 1, (part, counts)
        (count,) = counts
        assert sorted(entry["k"] for entry in shares) == list(range(1, count + 1))
        chosen = [
            item
            for k in range(1, count + 1)
            for item in share_items(part, items, (k, count))
        ]
        assert sorted(chosen, key=items.index) == items, part
    assert {entry["name"] for entry in matrix["part"]} == set(every)


def test_the_report_job_combines_each_sides_parts(tmp_path):
    """The report job's combine step, run as Actions runs it on the part
    jobs' downloads, gives each side the result of one whole measurement."""
    if not WORKFLOW.exists():
        pytest.skip("the .github folder is not part of an installed package")
    from policyengine_uk.tests.code_health.test_aggregate_impact_workflow import (
        run_step,
    )

    wholes = {}
    for side, (counted_once_shares, reform_shares) in (
        ("base", (3, 2)),
        ("head", (2, 5)),
    ):
        write_result(tmp_path / "whole" / side, *measured(label=side))
        wholes[side], _ = read_result(tmp_path / "whole" / side)
        measure_in_parts(tmp_path, counted_once_shares, reform_shares, label=side)
    runner_temp = tmp_path / "runner_temp"
    shutil.copytree(
        REPO / "policyengine_uk" / "utils" / "aggregate_impact",
        runner_temp / "tool" / "pe_uk_aggregate_impact",
    )
    python = tmp_path / "head" / ".venv" / "bin" / "python"
    python.parent.mkdir(parents=True)
    python.write_text(f'#!/bin/sh\nexec "{sys.executable}" "$@"\n')
    python.chmod(0o755)

    process, _ = run_step(
        "Combine each side's parts",
        tmp_path,
        GITHUB_WORKSPACE=str(tmp_path),
        RUNNER_TEMP=str(runner_temp),
    )

    assert process.returncode == 0, process.stdout + process.stderr
    for side, whole in wholes.items():
        combined, households = read_result(tmp_path / "measured" / side)
        assert combined["status"] == "ok", combined.get("error")
        assert without_timings(combined) == without_timings(whole), side
        assert households, side
