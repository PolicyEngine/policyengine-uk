"""Seconds and deepest nesting of calls for one home alone. Throwaway."""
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


def cases(which):
    if which == "worst":
        return [(f"w{i}", h) for i, h in enumerate(carer_homes(12, 1))] + [(f"m{i}", h) for i, h in enumerate(chk_homes(12, 13, "carer")) if i in (1, 6, 8)]
    if which == "uc":  # working families in all nations, without carers
        return [(f"t{i}", h) for i, h in enumerate(chk_homes(10, 21, "ctr"))] + [(f"c{i}", h) for i, h in enumerate(chk_homes(10, 22, "tfc"))]
    return [(f"o{i}", h) for i, h in enumerate(zz_homes(12, 501))] + [(f"a{i}", h) for i, h in enumerate(chk_homes(12, 502, "any"))]


def run(home, year, reform=None, deep=False):
    sim = Simulation(situation=situation([home], year), **({"reform": reform} if reform else {}))
    most = 0
    if deep:
        depth = 0

        def count(frame, event, arg):
            nonlocal depth, most
            if event == "call":
                depth += 1
                if depth > most:
                    most = depth
            elif event == "return":
                depth -= 1
        sys.setrecursionlimit(4000)
    signal.signal(signal.SIGALRM, stop)
    signal.alarm(100)
    begin = time.perf_counter()
    try:
        if deep:
            sys.setprofile(count)
        net = round(float(np.asarray(sim.calculate("household_net_income", year))[0]), 2)
    except (Exception, TooLong) as e:
        net = type(e).__name__
    finally:
        sys.setprofile(None)
        signal.alarm(0)
    return round(time.perf_counter() - begin, 2), most, net


if __name__ == "__main__":
    which, out = sys.argv[1:]
    first = zz_homes(1, 1)[0]
    run(first, 2021)
    run(first, 2021, ALLOWANCE)
    rows = {"origin": policyengine_uk.__file__}
    for name, home in cases(which):
        for year in (2019, 2020, 2021):
            seconds = min(run(home, year)[0] for _ in range(2))
            _, depth, net = run(home, year, deep=True)
            reform = {k: {str(year): 13_000} for k in ALLOWANCE}
            slow, _, reformed = run(home, year, reform)
            rows[f"{name}|{year}"] = (seconds, depth, net, slow, reformed)
    json.dump(rows, open(out, "w"))
