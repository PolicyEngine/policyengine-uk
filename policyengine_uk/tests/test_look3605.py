"""Throwaway look: made-up homes, main's code against the repair's."""
import os
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

HERE = Path(__file__).resolve().parent
PACKAGE = HERE.parent
N = int(os.environ.get("LOOK_N", 220))


def tree(tmp, main):
    dst = Path(tmp) / ("main" if main else "repair")
    shutil.copytree(PACKAGE, dst / "policyengine_uk", ignore=shutil.ignore_patterns("tests", "*.h5", "__pycache__"))
    if main:
        for f in (HERE / "look3605_main").rglob("*.txt"):
            rel = str(f.relative_to(HERE / "look3605_main"))[:-4]
            (dst / rel).write_text(f.read_text())
        (dst / "policyengine_uk/variables/gov/social_security_scotland/carers_allowance_supplement.py").unlink()
        (dst / "policyengine_uk/variables/gov/dwp/legacy_means_test_uncounted_benefit_income_tax.py").unlink()
        shutil.rmtree(dst / "policyengine_uk/parameters/gov/social_security_scotland/carers_allowance_supplement")
    shutil.copy(HERE / "look3605_homes.py", dst / "homes.py")
    return dst


def go(root, year, mode, out, extra="-"):
    r = subprocess.run([sys.executable, "homes.py", str(year), str(N), mode, str(out), str(extra)], cwd=root,
                       env={**os.environ, "PYTHONPATH": str(root)}, capture_output=True, text=True)
    assert r.returncode == 0, str(root)[-8:] + " " + r.stderr[:300] + " ... " + " | ".join(l for l in r.stderr.splitlines() if "Error" in l)[:900]
    z = dict(np.load(out))
    assert str(z.pop("where")).startswith(str(root)), "wrong tree"
    return z


@pytest.mark.parametrize("year", [2016, 2018, 2019, 2020, 2021, 2022, 2023, 2024, 2025, 2026, 2027])
def test_look(year, tmp_path):
    repair, main = tree(tmp_path, False), tree(tmp_path, True)
    new = go(repair, year, "x", tmp_path / "new.npz")
    old = go(main, year, "x", tmp_path / "old.npz")
    zero = go(repair, year, "zero", tmp_path / "zero.npz")
    sys.path.insert(0, str(HERE))
    from look3605_homes import drawn, fixed, over
    homes = fixed() + over(120, 5 + year) + drawn(N, 3605 + year)
    names = [h[0] for h in homes]
    scot = np.array([h[2]["country"] == "SCOTLAND" for h in homes])
    S = new["carers_allowance_supplement"]
    W = new["scottish_carer_supplement"]
    got = (S > 0) | (W > 0)
    lines = [f"## {year}: homes {len(homes)} scot {scot.sum()} half-yearly {(S > 0).sum()} weekly {(W > 0).sum()}"]
    if (S > 0).any():
        add = go(main, year, "add", tmp_path / "add.npz", tmp_path / "new.npz")
        d = new["p_income_tax"] - add["p_income_tax"]
        lines.append(f"tax oracle max diff {np.abs(d).max():.3f} n>{.03}: {(np.abs(d) > .03).sum()}; tax rises {(new['p_income_tax'] - old['p_income_tax'] > .02).sum()}")
    def show(label, mask, a, b, keys):
        for k in keys:
            if k in a and k in b:
                d = a[k] - b[k]
                bad = mask & (np.abs(d) > .03)
                if bad.any():
                    ix = np.flatnonzero(bad)
                    ix = ix[np.argsort(-np.abs(d[ix]))][:5]
                    lines.append(f"{label} {k} n={bad.sum()} " + "; ".join(f"{names[i]} {b[k][i]:.2f}->{a[k][i]:.2f}" for i in ix))
    skip = ("p_", "carers_allowance_supplement", "scottish_carer")
    keys = [k for k in new if not k.startswith(skip)]
    show("NOT-SCOT", ~scot, new, old, keys)
    show("SCOT-NONE", scot & ~got, new, old, keys)
    awards = "income_support jsa_income esa_income pension_credit housing_benefit tax_credits universal_credit council_tax_benefit student_loan_repayment winter_fuel_allowance child_benefit".split()
    show("GOT", got, new, old, awards + ["tax_credits_current_year_income", "uc_unearned_income", "uc_earned_income"])
    show("ZERO", got, new, zero, awards)
    for k in ("pension_credit", "housing_benefit", "council_tax_benefit", "income_support", "universal_credit"):
        for lab, m in (("eng", ~scot), ("scot none", scot & ~got), ("scot got", got)):
            d = (new[k] - old[k])[m]
            lines.append(f"MOVE {k} {lab}: up {(d > .03).sum()} max {d.max():.2f} down {(d < -.03).sum()} max {d.min():.2f} of {m.sum()}")
    for i, name in enumerate(names):
        if name.startswith("ex "):
            lines.append(f"EX {name}: " + " ".join(f"{k} {old[k][i]:.2f}->{new[k][i]:.2f}" for k in ("housing_benefit", "pension_credit", "council_tax_benefit")))
    text = "\n".join(lines)
    print(text)
    out = os.environ.get("GITHUB_STEP_SUMMARY")
    assert False, "\n" + text
