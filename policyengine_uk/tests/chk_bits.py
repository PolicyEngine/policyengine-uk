"""The same results from either checkout, for a comparison to the bit. Throwaway."""
import json
import random
import sys

import numpy as np

from policyengine_uk import Simulation
from policyengine_uk.programs import budget_variables

from chk_draw import homes, situation


def with_entry(drawn, name, seed, high):
    rng = random.Random(seed)
    for _, units, _ in drawn:
        first = units[next(iter(units))]
        if rng.random() < 0.7:
            first[name] = rng.choice([0, rng.randrange(0, high)])
    return drawn


def bits(cases):
    out = {}
    names = [*dict.fromkeys([*budget_variables("benefit"), *budget_variables("tax")]), "household_net_income", "uc_maximum_amount", "uc_income_reduction", "uc_work_allowance", "uc_earned_income", "forgoes_universal_credit_for_tax_free_childcare"]
    for i, c in enumerate(cases):
        drawn = homes(c["count"], c["seed"], c.get("mode", "any"))
        if c.get("enter"):
            drawn = with_entry(drawn, c["enter"], c["seed"], c.get("high", 6_000))
        kw = {"reform": c["reform"]} if c.get("reform") else {}
        sim = Simulation(situation=situation(drawn, c["year"]), **kw)
        for v in names:
            try:
                out[f"{i}|{v}"] = np.asarray(sim.calculate(v, c["year"]), float)
            except Exception as e:
                out[f"{i}|{v}"] = np.array([hash(type(e).__name__) % 97], float) * 0 - 1e9
                out[f"{i}|{v}|error"] = np.array([type(e).__name__])
    return out


def depth(which, year):
    """The lowest limit on nested calls with which a draw of homes with carers works out."""
    from chk_wcarers import carer_homes
    drawn = carer_homes(70, 1) if which == "w" else homes(70, 13, "carer")
    f, n = sys._getframe(), 0
    while f:
        n += 1
        f = f.f_back
    low, high = 760, 1016
    while high - low > 16:
        mid = (low + high) // 2
        sim = Simulation(situation=situation(drawn, year))
        sys.setrecursionlimit(mid + n)
        try:
            sim.calculate("household_net_income", year)
            high = mid
        except Exception:
            low = mid
        finally:
            sys.setrecursionlimit(3000)
    return high


REFORMS = {
    "none": None,
    "allowance": {"gov.hmrc.income_tax.allowances.personal_allowance.amount": {"2021": 13_000}},
    "guarantee": {"gov.dwp.pension_credit.guarantee_credit.minimum_guarantee.SINGLE": {"2021": 190}},
    "child benefit": {"gov.hmrc.child_benefit.amount.additional": {"2021": 20}},
    "taper": {"gov.dwp.universal_credit.means_test.reduction_rate": {"2021": 0.5}},
    "freeze": {"gov.contrib.freeze_pension_credit": {"2021": True}},
    "basic income": {"gov.contrib.ubi_center.basic_income.amount.flat": {"2021": 500}},
    "council tax": {"gov.contrib.abolish_council_tax": {"2021": True}},
}


def works(which, extra):
    """Whether each reform works out at Python's own limit, with ``extra`` more calls around it."""
    from chk_wcarers import carer_homes
    drawn = carer_homes(120, 1) if which == "w" else homes(120, 13, "carer")
    out = []
    for name, reform in REFORMS.items():
        f, n = sys._getframe(), 0
        while f:
            n += 1
            f = f.f_back
        kw = {"reform": reform} if reform else {}
        try:
            sim = Simulation(situation=situation(drawn, 2021), **kw)
        except Exception as e:
            out.append(f"{name}:NOTBUILT-{str(e)[:40]}")
            continue
        sys.setrecursionlimit(1000 + n - extra)
        try:
            total = float(np.asarray(sim.calculate("household_net_income", 2021)).sum())
            out.append(f"{name}:ok {total:.0f}")
        except Exception as e:
            out.append(f"{name}:{'TOODEEP' if 'ecursion' in str(e) + type(e).__name__ else type(e).__name__}")
        finally:
            sys.setrecursionlimit(3000)
    return " | ".join(out)


if __name__ == "__main__":
    job = json.loads(sys.argv[1])
    if "works" in job:
        print("WORKS", works(*job["works"]))
    elif "depth" in job:
        print("DEPTH", depth(*job["depth"]))
    else:
        np.savez(job["out"], **bits(job["cases"]))
