import pytest
from policyengine_uk import Microsimulation, Simulation
from policyengine_uk.tests.test_uc_first_reclaim import OUTPUTS, _history, _simulate


def make(claims, year=2026):
    history = {name: {} for name in _history()}
    for claim in claims:
        for name, values in _history().items():
            last, this = values["2022-06"], values["2022-07"]
            if name == "uc_reclaim_maximum_amount":
                last = this = 424.90
            if name == "uc_reclaim_work_allowance":
                last = this = 0
            if name == "uc_reclaim_earnings":
                last, this = 3500, 0
            history[name][f"{year}-{claim - 1:02}"] = last
            history[name][f"{year}-{claim:02}"] = this
    return _simulate(history)


def tried(f, *a, **k):
    try:
        x = f(*a, **k)
        return str(getattr(x, "tolist", lambda: x)())
    except Exception as e:
        return f"{type(e).__name__}: {str(e)[:70]}"


def test_show():
    out = []
    for claims in ((12,), (7, 12)):
        for first in (False, True):
            s = make(claims)
            if first:
                [s.calculate(o, f"2026-{c:02}") for o in OUTPUTS for c in claims]
            for o in OUTPUTS:
                out.append(f"{claims} months first={first} {o}: year {tried(s.calculate, o, 2026)} | add {tried(s.calculate_add, o, 2026)} | none {tried(s.calculate, o)} | add none {tried(s.calculate_add, o)}")
                out.append(f"   output {tried(s.calculate_output, o, 2026)} | divide {tried(s.calculate_divide, o, 2026)} | array {tried(s.get_array, o, 2026)} | frame {tried(s.calculate_dataframe, [o], 2026)} | household {tried(s.calculate, o, 2026, map_to='household')}")
                out.append(f"   Dec {tried(s.calculate, o, '2026-12')} add {tried(s.calculate_add, o, '2026-12')} array {tried(s.get_array, o, '2026-12')} 15 Dec {tried(s.calculate, o, 'month:2026-12-15')} two months {tried(s.calculate, o, 'month:2026-11:2')} clone {tried(s.clone().calculate, o, 2026)}")
            out.append("   inputs for a year: " + tried(s.calculate, "uc_reclaim_earnings", 2026) + " UC " + tried(s.calculate, "universal_credit", 2026))
    s = make((12,), 2022)
    out.append("2022: " + tried(s.calculate, OUTPUTS[0], 2022) + " " + tried(s.calculate, OUTPUTS[2], "2022-12"))
    pytest.fail("\n".join(out))
