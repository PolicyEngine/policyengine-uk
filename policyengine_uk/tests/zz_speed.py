"""Seconds and deepest nesting of calls for one home alone. Throwaway."""
import gc
import json
import signal
import sys
import time

import numpy as np

import policyengine_uk
from policyengine_uk import Simulation

from chk_draw import homes as chk_homes, situation
from chk_wcarers import carer_homes
from zz_homes import homes as zz_homes

ALLOWANCE = {"gov.hmrc.income_tax.allowances.personal_allowance.amount": {"2021": 13_000}}


class TooLong(BaseException):
    pass


def stop(*_):
    raise TooLong()


START = time.time()


def cases(which):
    """(name, home, years)"""
    three, one = (2021, 2019, 2020), (2021,)
    if which == "worst":
        w, m = carer_homes(12, 1), chk_homes(12, 13, "carer")
        return [(f"w{i}", w[i], three) for i in (4, 9, 10, 1)] + [(f"m{i}", m[i], three) for i in (1, 8)]
    if which == "ordinary":
        return [(f"o{i}", h, three if i < 4 else one) for i, h in enumerate(zz_homes(12, 501))] + [(f"a{i}", h, one) for i, h in enumerate(chk_homes(10, 502, "any"))]
    if which == "uc":
        return [(f"t{i}", h, one) for i, h in enumerate(chk_homes(7, 21, "ctr"))] + [(f"c{i}", h, one) for i, h in enumerate(chk_homes(7, 22, "tfc"))]
    # Homes in Scotland and Wales with a small child or two families: most to work out.
    many = [(f"s{i}", h, one) for i, h in enumerate(chk_homes(260, 503, "any")) if h[2]["region"] in ("SCOTLAND", "WALES") and any(p["age"] < 4 for p in h[0].values()) and any(u.get("would_claim_uc") for u in h[1].values()) and not any("caring" in k for p in h[0].values() for k in p)]
    return many[:18]


MOST, CHAIN = [0], []
original = Simulation.calculate


def deep_calculate(self, *a, **k):
    f, n = sys._getframe(), 0
    while f:
        n += f.f_code is not deep_calculate.__code__  # leave this wrapper out
        f = f.f_back
    if n > MOST[0]:
        MOST[0] = n
        CHAIN[:] = []
        f = sys._getframe()
        while f:
            v = f.f_locals.get("variable_name") if f.f_code.co_name == "calculate" else None
            if v and (not CHAIN or CHAIN[-1] != v):
                CHAIN.append(v)
            if f.f_code.co_name in ("household_subset", "in_each_part_of_the_year", "reduction_on_one_test_for_the_year", "benefits_less_income_tax"):
                CHAIN.append("[" + f.f_code.co_name[:12] + "]")
            f = f.f_back
    return original(self, *a, **k)


def run(home, year, reform=None, deep=False):
    sim = Simulation(situation=situation([home], year), **({"reform": reform} if reform else {}))
    MOST[0], base, f = 0, 0, sys._getframe()
    while f:
        base += 1
        f = f.f_back
    if deep:
        Simulation.calculate = deep_calculate
        sys.setrecursionlimit(4000)
    signal.signal(signal.SIGALRM, stop)
    signal.alarm(60)
    gc.collect()
    gc.disable()
    begin = time.perf_counter()
    try:
        net = round(float(np.asarray(sim.calculate("household_net_income", year))[0]), 2)
    except (Exception, TooLong) as e:
        net = type(e).__name__
    finally:
        signal.alarm(0)
        gc.enable()
        Simulation.calculate = original
        sys.setrecursionlimit(4000)
    return round(time.perf_counter() - begin, 2), MOST[0] - base, net


if __name__ == "__main__":
    which, out, budget = sys.argv[1], sys.argv[2], float(sys.argv[3])
    sys.setrecursionlimit(4000)
    first = zz_homes(1, 1)[0]
    for year in (2019, 2020, 2021):
        run(first, year)
    run(first, 2021, ALLOWANCE)
    rows = {"origin": policyengine_uk.__file__}
    for name, home, years in cases(which):
        for year in years:
            if time.time() - START > budget:
                break
            seconds, _, net = run(home, year)
            seconds = min(seconds, run(home, year)[0])
            _, depth, _ = run(home, year, deep=True)
            reform = {k: {str(year): 13_000} for k in ALLOWANCE}
            slow, _, reformed = run(home, year, reform)
            slow = min(slow, run(home, year, reform)[0])
            rows[f"{name}|{year}"] = (seconds, depth, net, slow, reformed)
            json.dump(rows, open(out, "w"))
