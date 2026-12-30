"""Measuring each part of a checkout in shares, on separate runners.

The Aggregate impact workflow measures a checkout in two parts, ``model``
and ``reforms`` (test_aggregate_impact_parts.py), and each part in shares,
one job each: a model share checks every n-th of the partition's components
and a reforms share costs a run of the standard reforms. ``join`` combines
the shares. These tests hold the shares to checking every component and
costing every reform exactly once, and the joined result to being the whole
measurement's, apart from its timings, on a small fake simulation whose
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

from policyengine_uk.utils.aggregate_impact import TOOL_SCHEMA
from policyengine_uk.utils.aggregate_impact import measure as measuring
from policyengine_uk.utils.aggregate_impact.__main__ import main
from policyengine_uk.utils.aggregate_impact.join import join
from policyengine_uk.utils.aggregate_impact.measure import (
    read_result,
    share_items,
    write_result,
)
from policyengine_uk.utils.aggregate_impact.partition import parse_partition
from policyengine_uk.utils.aggregate_impact.reforms import parse_reforms
from policyengine_uk.utils.aggregate_impact.spec import load_spec

REPO = Path(__file__).resolve().parents[3]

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
    "spec_sha256": "the-spec",
    "reforms_sha256": "the-reforms",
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
    },
    # join compares each part's partition by its file's hash.
    sha256="the-partition",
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
            "machine": "arm",
            "policyengine_uk_fingerprint": FINGERPRINT,
            "distributions": ["numpy==1"],
            "distributions_sha256": "the-environment",
        },
    )


def measured(part=None, share=(1, 1), label="head"):
    return measuring.measure(
        FakeSimulation(),
        build_reformed,
        PARTITION,
        SPEC,
        label=label,
        reforms=REFORMS,
        provenance={**PROVENANCE, "git_ref": label},
        fingerprint_at_start=FINGERPRINT,
        part=part,
        share=share,
    )


def measure_in_shares(folder, model_shares, reform_shares, label="head"):
    """Write each share's result as its job does, and return the directories
    by part, last share first, as a shell's glob may list them in any order.
    """
    directories = {}
    for part, count in (("model", model_shares), ("reforms", reform_shares)):
        directories[part] = []
        for k in range(1, count + 1):
            directory = folder / f"aggregate-impact-{part}-{k}" / label
            write_result(directory, *measured(part, (k, count), label=label))
            directories[part].insert(0, directory)
    return directories


def run_join(directories, out, label="head"):
    arguments = ["join", "--label", label, "--out", str(out)]
    for part, listed in directories.items():
        for directory in listed:
            arguments += [f"--{part}", str(directory)]
    return main(arguments)


def without_timings(result):
    """The result as its file holds it, timings aside; NaN reads as NaN."""
    return json.dumps(
        {key: value for key, value in result.items() if key != "timings"},
        sort_keys=True,
        allow_nan=True,
    )


def read(directory):
    return json.loads((Path(directory) / "result.json").read_text())


@pytest.mark.parametrize(
    "model_shares, reform_shares", [(1, 1), (2, 3), (3, 2), (7, 5), (9, 6)]
)
def test_joined_shares_equal_one_measurement(tmp_path, model_shares, reform_shares):
    """Also with more shares than components or reforms, so that some are
    empty."""
    whole_result, whole_households = measured()
    write_result(tmp_path / "whole", whole_result, whole_households)
    whole, households = read_result(tmp_path / "whole")
    directories = measure_in_shares(tmp_path / "parts", model_shares, reform_shares)

    assert run_join(directories, tmp_path / "joined") == 0
    joined = read(tmp_path / "joined")

    assert joined["status"] == "ok", joined.get("error")
    assert "part" not in joined and "share" not in joined
    assert without_timings(joined) == without_timings(whole)
    assert set(joined["timings"]) == set(whole["timings"]) | {"part_totals"}
    # The deciles are compared on the first model share's runner.
    _, first_households = read_result(directories["model"][-1])
    assert first_households.keys() == households.keys()
    for year, columns in households.items():
        assert first_households[year].keys() == columns.keys()
        for name, values in columns.items():
            # NaN equals NaN here, and text columns compare as text.
            np.testing.assert_array_equal(
                first_households[year][name], values, err_msg=f"{year} {name}"
            )


def test_the_fake_measurement_reaches_what_joining_could_get_wrong():
    """A failing and a skipped component, a declared double count, a variable
    not finite at baseline, a figure too small to publish, a reform that
    fails to respond and one that does not run."""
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


def test_only_the_first_model_share_keeps_household_detail(tmp_path):
    for part, share in (("model", (2, 2)), ("reforms", (1, 2)), ("reforms", (2, 2))):
        result, households = measured(part, share)
        assert not households
        folder = tmp_path / f"{part}-{share[0]}"
        write_result(folder, result, households)
        assert sorted(p.name for p in folder.iterdir()) == ["result.json"]
    _, households = measured("model", (1, 2))
    assert households


def test_model_shares_take_every_nth_component_and_reform_shares_runs():
    """A model share's cost per component comes in runs (the benefits with
    many recipients sit together in the partition), so its shares take every
    n-th component. The reforms' costs are even, so their shares are
    consecutive."""
    letters = list("abcdefg")
    assert [share_items("model", letters, (k, 3)) for k in (1, 2, 3)] == [
        ["a", "d", "g"],
        ["b", "e"],
        ["c", "f"],
    ]
    assert [share_items("reforms", letters, (k, 3)) for k in (1, 2, 3)] == [
        ["a", "b"],
        ["c", "d"],
        ["e", "f", "g"],
    ]


def test_each_share_records_what_it_measured():
    components = PARTITION.component_variables()
    second, _ = measured("model", (2, 3))
    assert second["part"] == "model"
    assert second["share"] == {
        "k": 2,
        "n": 3,
        "of": components,
        "items": components[1::3],
    }
    assert [row["variable"] for row in second["guard"]["components"]] == (
        components[1::3]
    )
    # Only the first model share measures the years.
    assert second["metrics"] == [] and "year_2025" not in second["timings"]
    assert [check["id"] for check in second["checks"]] == ["closure"]
    first, _ = measured("model", (1, 3))
    assert first["metrics"] and "year_2025" in first["timings"]
    reforms, _ = measured("reforms", (1, 2))
    assert reforms["share"]["items"] == ["raise_a", "cut_a"]
    assert [outcome["id"] for outcome in reforms["reforms"]] == ["raise_a", "cut_a"]
    later, _ = measured("reforms", (2, 2))
    checks = {check["id"] for check in reforms["checks"]}
    assert "determinism:rebuilt_baseline" in checks
    assert "determinism:rebuilt_baseline" not in {c["id"] for c in later["checks"]}
    # The checks that read the whole part wait for join.
    for result in (second, first, reforms, later):
        ids = {check["id"] for check in result["checks"]}
        assert not ids & {"finite:metrics", "model:unchanged", "counted_once:tax_a"}
        assert not [i for i in ids if i.startswith("reform_runs:")]
    whole_model, _ = measured("model")
    assert whole_model["share"] == {
        "k": 1,
        "n": 1,
        "of": components,
        "items": components,
    }


def test_only_a_part_is_measured_in_shares(tmp_path):
    with pytest.raises(ValueError, match="Only a part"):
        measured(None, (1, 2))
    with pytest.raises(ValueError, match="k of n"):
        measured("model", (3, 2))
    out = tmp_path / "out"
    assert main(["measure", "--label", "head", "--share", "1/2", "--out", str(out)])
    assert "--share needs --part" in read(out)["error"]


def failed_join(directories, tmp_path):
    assert run_join(directories, tmp_path / "joined") == 1
    failed = read(tmp_path / "joined")
    assert failed["status"] == "crashed"
    return failed["error"]


def test_a_missing_or_duplicate_share_is_a_crash(tmp_path):
    directories = measure_in_shares(tmp_path / "parts", 3, 2)
    missing = {**directories, "model": directories["model"][1:]}
    assert "Missing model share 3 of 3 for head" in failed_join(
        missing, tmp_path / "missing"
    )
    shutil.rmtree(directories["reforms"][0])
    shutil.rmtree(directories["reforms"][1])
    assert "Missing reforms part for head" in failed_join(
        directories, tmp_path / "none"
    )
    again = measure_in_shares(tmp_path / "again", 3, 2)
    again["model"].append(again["model"][0])
    assert "Duplicate model share 3 of 3" in failed_join(again, tmp_path / "duplicate")


def test_a_crashed_share_keeps_its_error(tmp_path, monkeypatch):
    directories = measure_in_shares(tmp_path / "parts", 3, 2)

    def crash():
        raise ValueError("broken")

    monkeypatch.setattr(measuring, "model_fingerprint", crash)
    crashed = directories["model"][1]
    arguments = ["measure", "--label", "head", "--part", "model", "--share", "2/3"]
    assert main([*arguments, "--out", str(crashed)]) == 1
    assert read(crashed)["share"] == {"k": 2, "n": 3}
    error = failed_join(directories, tmp_path)
    assert "ValueError: broken" in error
    assert "model part, share 2 of 3 crashed" in error.splitlines()[-1]


def _changed(result, change):
    if change == "commit":
        result["provenance"]["git_sha"] = "another"
    elif change == "packages":
        result["runtime"]["distributions_sha256"] = "other"
    elif change == "model":
        result["runtime"]["policyengine_uk_fingerprint"] = None
    elif change == "years":
        result["years"] = result["years"][:-1]
    elif change == "items":
        result["share"]["items"] = result["share"]["items"][:-1]
    elif change == "rows":
        result["guard"]["components"] = result["guard"]["components"][:-1]
    elif change == "count":
        result["share"]["n"] = 4
    elif change == "no share":
        result["share"]["k"] = 0
    elif change == "list":
        result["share"]["of"] = result["share"]["of"][::-1]
    elif change == "figures":
        result["metrics"] = read(result["first"])["metrics"]
    elif change == "costings":
        result["metrics"] = read(result["first"])["metrics"]
    elif change == "tolerance":
        result["guard"]["tolerance"] = 1.0
    elif change == "not run":
        result["guard"] = {"status": "skipped", "reason": "not requested"}
    result.pop("first", None)


@pytest.mark.parametrize(
    "change, part, problem",
    [
        ("commit", "model", "model share 2 of 3: Parts have different"),
        ("packages", "reforms", "reforms share 2 of 2: Parts have different"),
        ("model", "model", "policyengine_uk_fingerprint"),
        ("years", "reforms", "Parts have different years"),
        ("items", "model", "model share 2 of 3 measured other items"),
        ("rows", "model", "model share 2 of 3 measured other items"),
        ("count", "model", "different counts"),
        ("no share", "model", "A model part for head has no share k of n"),
        ("list", "model", "The model shares divide different lists"),
        ("figures", "model", "model share 2 of 3 measured figures"),
        ("costings", "reforms", "Two reforms shares give reforms."),
        ("tolerance", "model", "The model shares checked with different tolerances"),
        ("not run", "model", "counted-once checks did not all run"),
    ],
)
def test_shares_of_different_measurements_are_not_joined(
    tmp_path, change, part, problem
):
    directories = measure_in_shares(tmp_path / "parts", 3, 2)
    # The second share; the lists hold the last share first.
    directory = directories[part][-2]
    result = read(directory)
    result["first"] = directories[part][-1]
    _changed(result, change)
    write_result(directory, result)
    assert problem in failed_join(directories, tmp_path)


def test_skipped_shares_give_a_skipped_head(tmp_path):
    """A Dependabot run: each share's job writes a skipped head."""
    shares = []
    for part, count in (("model", 2), ("reforms", 3)):
        for k in range(1, count + 1):
            shares.append(
                {
                    "schema": TOOL_SCHEMA,
                    "label": "head",
                    "part": part,
                    "share": {"k": k, "n": count},
                    "status": "skipped",
                    "reason": "no data access",
                }
            )
    models = [share for share in shares if share["part"] == "model"]
    reforms = [share for share in shares if share["part"] == "reforms"]
    assert join(models, reforms, label="head") == {
        "schema": TOOL_SCHEMA,
        "label": "head",
        "status": "skipped",
        "reason": "no data access",
    }
    with pytest.raises(ValueError, match="Missing reforms share 2 of 3"):
        join(models, reforms[::2], label="head")


def test_the_report_job_joins_every_share(tmp_path):
    """The report job's join, run as Actions runs it on the shares' artifacts,
    gives each side's whole measurement."""
    workflow_tests = REPO / "policyengine_uk" / "tests" / "code_health"
    if not (REPO / ".github").exists():
        pytest.skip("the .github folder is not part of an installed package")
    sys.path.insert(0, str(workflow_tests))
    try:
        from test_aggregate_impact_workflow import _runner, run_step
    finally:
        sys.path.remove(str(workflow_tests))
    report = tmp_path / "report_job"
    runner = _runner(report)
    whole = {}
    for label in ("base", "head"):
        measure_in_shares(report / "parts", 3, 2, label=label)
        whole[label] = measured(label=label)[0]
    # The first model share's runner compares the deciles. This fake model
    # has an income that is not a number, which they cannot rank, and they
    # are not what this test is about.
    first = report / "parts" / "aggregate-impact-model-1"
    (first / "deciles.json").write_text('{"deciles": {}, "decile_notes": []}')
    for label in ("base", "head"):
        shutil.rmtree(first / label / measuring.PRIVATE_DIRECTORY)

    compared, outputs = run_step(
        "Compare base with head", report, COMPLETE="true", **runner
    )

    assert compared.returncode == 0, compared.stdout + compared.stderr
    for label in ("base", "head"):
        joined = read(report / "report" / label)
        assert joined["status"] == "ok", joined.get("error")
        assert without_timings(joined) == without_timings(whole[label])
    summary = json.loads((report / "report" / "summary.json").read_text())
    assert summary["status"] in ("pass", "fail"), summary
