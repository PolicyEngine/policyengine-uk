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


HOLD = '("carers_allowance", "carer_support_payment", *TAXED_BUT_NOT_COUNTED_BENEFITS)'


@pytest.mark.parametrize("year", [2018, 2021, 2023, 2024, 2025, 2026, 2027])
def test_look(year, tmp_path):
    repair, main = tree(tmp_path, False), tree(tmp_path, True)
    held = tmp_path / "held"
    shutil.copytree(repair, held)
    f = held / "policyengine_uk/variables/gov/dwp/pension_credit/pension_credit_earnings_income_tax.py"
    s = f.read_text()
    a = "benefit: person(benefit, period)\n            for benefit in TAXED_BUT_NOT_COUNTED_BENEFITS"
    assert s.count(a) == 1
    f.write_text(s.replace(a, a.replace("TAXED_BUT_NOT_COUNTED_BENEFITS", HOLD)))
    new = go(repair, year, "x", tmp_path / "new.npz")
    old = go(main, year, "x", tmp_path / "old.npz")
    hold = go(held, year, "x", tmp_path / "hold.npz")
    truth = go(repair, year, "hold", tmp_path / "truth.npz", tmp_path / "new.npz")
    sys.path.insert(0, str(HERE))
    from look3605_homes import drawn, fixed, over
    homes = fixed() + over(N, 3605 + year) + drawn(60, 77 + year)
    names = [h[0] + h[2]["country"][0] for h in homes]
    lines = [f"## {year}: homes {len(homes)}"]
    for k in "income_support pension_credit housing_benefit council_tax_benefit universal_credit tax_credits household_net_income".split():
        e = {n: np.abs(x[k] - truth[k]) for n, x in dict(main=old, repair=new, held=hold).items()}
        got = (new["carers_allowance_supplement"] + new["scottish_carer_supplement"]) > 0
        for g, m in (("with", got), ("none", ~got)):
            line = f"{k} supplement {g}: off from truth " + " ".join(f"{n} {(m & (x > .03)).sum()}" for n, x in e.items())
            for n in ("repair", "held"):
                worse = m & (e[n] > e["main"] + .03)
                ix = np.flatnonzero(worse)
                ix = ix[np.argsort(-(e[n] - e["main"])[ix])][:4]
                line += f" | {n} worse than main {worse.sum()} " + "; ".join(f"{names[i]} m{old[k][i]:.2f} r{new[k][i]:.2f} h{hold[k][i]:.2f} t{truth[k][i]:.2f}" for i in ix)
            lines.append(line)
    assert False, "\n" + "\n".join(lines)
