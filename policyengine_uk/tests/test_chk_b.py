"""Throwaway: prints what it finds and fails on purpose."""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).parent))
from chk_bits import bits, depth  # noqa: E402
from chk_cmp import HERE, compare, main_tree, summary  # noqa: E402
from chk_draw import homes, situation  # noqa: E402

YEARS = [2015, 2016, 2017, 2018, 2019, 2020, 2022, 2023, 2024, 2025, 2026, 2028, 2030]


def on_main(**job):
    env = {**os.environ, "PYTHONPATH": str(main_tree())}
    r = subprocess.run([sys.executable, str(HERE / "chk_bits.py"), json.dumps(job)], env=env, capture_output=True, text=True)
    assert r.returncode == 0, "SIDE " + r.stderr[-1500:]
    return r.stdout


SETS = {
    "years": [dict(year=y, count=130, seed=200 + y, mode=m) for y in YEARS for m in ("any", "carer")],
    "entered": [dict(year=2021, count=300, seed=300 + k, enter=v, mode=m) for k, (v, m) in enumerate([("universal_credit", "any"), ("universal_credit_pre_benefit_cap", "any"), ("uc_income_reduction", "any"), ("universal_credit", "carer"), ("universal_credit", "tfc")])],
}


@pytest.mark.parametrize("name", SETS)
def test_bits(name):
    out = tempfile.mktemp(suffix=".npz")
    on_main(cases=SETS[name], out=out)
    main, here = dict(np.load(out)), bits(SETS[name])
    lines = [f"BITS {name} results {len(main)} same keys {main.keys() == here.keys()} errors main {sorted({str(v[0]) for k, v in main.items() if k.endswith('error')})}"]
    for k in main:
        if k.endswith("error"):
            continue
        a, b = main[k], here[k]
        if a.shape != b.shape or not np.array_equal(a, b, equal_nan=True):
            i, v = k.split("|")
            lines.append(f"DIFF {SETS[name][int(i)]} {v} n={int((a != b).sum())} most {np.abs(a - b).max():.2f}")
    raise AssertionError("\n" + "\n".join(lines[:30])) from None


@pytest.mark.parametrize("which, year", [("w", 2021), ("m", 2021), ("w", 2019)])
def test_depth(which, year):
    here = depth(which, year)
    raise AssertionError(f"DEPTH {which} {year} here {here} main {on_main(depth=[which, year]).strip()}") from None


REFORMS = {
    "allowance": {"gov.hmrc.income_tax.allowances.personal_allowance.amount": {"2021": 9_000}},
    "freeze": {"gov.contrib.freeze_pension_credit": {"2021": True}, "gov.dwp.pension_credit.guarantee_credit.minimum_guarantee.SINGLE": {"2021": 190}},
}


@pytest.mark.parametrize("name", REFORMS)
def test_reform(name):
    x = compare(300, 40 if name == "allowance" else 41, reform=REFORMS[name], mode="any" if name == "allowance" else "carer")
    raise AssertionError("\n" + "\n".join(summary(x, f"reform {name}", most=3))) from None


def test_axes():
    """The same home at many levels of pay, in one simulation by axes and on its own."""
    from policyengine_uk import Simulation

    lines = []
    for mode, k in (("carer", 3), ("carer", 9), ("tfc", 0), ("any", 17), ("any", 21)):
        home = homes(k + 1, 500, mode)[k]
        first = next(iter(home[0]))
        s = situation([home])
        s["people"][first].pop("employment_income", None)
        s["axes"] = [[{"name": "employment_income", "min": 6_000, "max": 50_000, "count": 23, "period": 2021}]]
        many = np.asarray(Simulation(situation=s).calculate("household_net_income", 2021))
        each = []
        for pay in np.linspace(6_000, 50_000, 23):
            one = situation([home])
            one["people"][first]["employment_income"] = {2021: float(pay)}
            each.append(float(Simulation(situation=one).calculate("household_net_income", 2021)[0]))
        lines.append(f"AXES {mode}{k} n={len(many)} most {np.abs(many - np.array(each)).max():.4f}")
    raise AssertionError("\n" + "\n".join(lines)) from None
