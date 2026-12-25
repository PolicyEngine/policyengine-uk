import warnings
from collections import Counter

import numpy as np
import pytest

from policyengine_uk import Simulation

warnings.simplefilter("ignore")
G = "trade_loss_relief_against_general_income"


def home(people, region="LONDON", **extra):
    return {
        "people": people,
        "benunits": {f"{n}_f": {"members": [n]} for n in people},
        "households": {
            f"{n}_h": {"members": [n], "region": {"2010": region}} for n in people
        },
        **extra,
    }


def show(name, make):
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            return f"{name}: {make()}"
    except Exception as e:
        return f"{name}: {type(e).__name__} {str(e)[:170]!r}"


def vals(s, *asks):
    return [(v[:12], y, np.asarray(s.calculate(v, y)).tolist()) for v, y in asks]


def ax(name, i, period, lo, hi, count=2):
    a = {"name": name, "index": i, "min": lo, "max": hi, "count": count}
    if period is not None:
        a["period"] = period
    return a


BASE = {
    "age": {2024: 40},
    "employment_income": {2024: 0},
    "self_employment_income": {2024: 0, 2025: 2_000},
    "trading_allowance_deduction": {2024: 0},
}
ASK = [
    (G, 2024),
    ("loss_relief", 2025),
    ("loss_relief", 2026),
    ("taxable_self_employment_income", 2025),
]


def test_report():
    out = []
    ann, bob = dict(BASE), {**BASE, "trading_loss": {2024: 10_000}}
    axes = [[ax("loss_relief", 0, "2025", 0, 7_000)]]
    out.append(show("R1", lambda: vals(Simulation(situation=home({"ann": ann, "bob": bob}, axes=axes)), *ASK)))
    bob2 = {**bob, "loss_relief": {2025: 10_000}}
    out.append(show("R1 all given", lambda: vals(Simulation(situation=home({"ann": ann, "bob": bob2}, axes=axes)), *ASK)))
    ann3 = {**BASE, "loss_relief": {2025: 7_000}}
    axes3 = [[ax("trading_loss", 1, "2024", 5_000, 10_000)]]
    out.append(show("R1 inverse", lambda: vals(Simulation(situation=home({"ann": ann3, "bob": dict(BASE)}, axes=axes3)), *ASK)))
    for lost in (0, 5_000):
        a = {"age": {2014: 40}, "loss_relief": {2014: 7_000}, "self_employment_income": {2014: 3_000, 2015: 8_000}, "trading_allowance_deduction": {2014: 0, 2015: 0}}
        b = {"age": {2014: 40}, "loss_relief": {2014: 0}, "trading_loss": {2014: lost}}
        out.append(show(f"R2 {lost}", lambda: vals(Simulation(situation=home({"ann": a, "bob": b})), ("taxable_self_employment_income", 2014), ("loss_relief", 2015), ("taxable_self_employment_income", 2015), ("loss_relief", 2016))))
    # odd spellings and periods
    for p in ("year:2025", "2025-01", "year:2025:2", "month:2025-01:12", "ETERNITY", "2025-01-01", 2025):
        out.append(show(f"axis {p}, bob given", lambda: vals(Simulation(situation=home({"ann": {**BASE, "trading_loss": {2024: 9_000}}, "bob": bob2}, axes=[[ax("loss_relief", 0, p, 0, 7_000)]])), *ASK[1:2])))
        out.append(show(f"axis {p} alone", lambda: vals(Simulation(situation=home({"ann": ann, "bob": dict(BASE)}, axes=[[ax("loss_relief", 0, p, 0, 7_000)]])), *ASK[1:2])))
        out.append(show(f"ann person {p}, bob loss", lambda: vals(Simulation(situation=home({"ann": {**BASE, "loss_relief": {p: 7_000}}, "bob": bob})), *ASK[1:2])))
        out.append(show(f"bob loss at {p} shifted", lambda: vals(Simulation(situation=home({"ann": {**BASE, "loss_relief": {2026: 7_000}}, "bob": {**BASE, "trading_loss": {p: 10_000}}})), ("trading_loss", 2025), ("loss_relief", 2026))))
    raise AssertionError("\n" + "\n".join(out))


def test_grid():
    out, bad, errors = [], [], Counter()
    for region in ("LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND"):
        for year in (2006, 2008, 2012, 2014, 2015, 2016, 2017, 2020, 2024, 2026, 2030, 2034):
            people = {}
            for i, age in enumerate((8, 17, 30, 45, 63, 70, 85)):
                people[f"p{i}"] = {
                    "age": {year: age},
                    "employment_income": {year: 0},
                    "self_employment_income": {year: 0, year + 1: 5_000, year + 2: 0},
                    "trading_allowance_deduction": {year: 0},
                    "state_pension": {year: 9_000 if age > 66 else 0},
                    "trading_loss": {year: 20_000},
                }
            s = Simulation(situation=home(people, region))
            try:
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore")
                    o = s.calculate("loss_relief", year + 1).tolist()
                    r = s.calculate(G, year).tolist()
                    t = s.calculate("taxable_self_employment_income", year + 1).tolist()
                    c = s.calculate("loss_relief", year + 2).tolist()
                    if year >= 2015:
                        s.calculate("household_net_income", year + 1)
                    s.calculate("household_net_income", 2027)
                want = [20_000 - x for x in r]
                ok = (year < 2015 and not any(o)) or (np.allclose(o, want) and t == [0] * 7 and np.allclose(c, [w - 5_000 for w in want]))
                if not ok:
                    bad.append(f"{region} {year} r={r} o={o} t={t} c={c}")
            except Exception as e:
                errors[f"{year} {type(e).__name__} {str(e)[:150]}"] += 1
    raise AssertionError("\nbad:\n" + "\n".join(bad[:20]) + "\nerrors:\n" + "\n".join(f"{n} {k}" for k, n in errors.items()))


def test_changes():
    out = []
    P = {"age": {2025: 40}, "employment_income": {2025: 0}, "self_employment_income": {2025: 0, 2027: 2_000, 2028: 0}, "trading_allowance_deduction": {2025: 0}, "trading_loss": {2025: 10_000}}

    def go():
        s = Simulation(situation=home({"ann": dict(P)}))
        a = lambda sim=s, y=2030: float(sim.calculate("loss_relief", y)[0])
        got = [a()]
        b = s.get_branch("b")
        b.set_input("loss_relief", 2026, np.array([0.0]))
        got += ["branch", a(b, 2027), a(b), a()]
        s.set_input("trading_loss", 2026, np.array([1_000.0]))
        got += ["loss26", a(), a(s, 2031)]
        s.set_input("loss_relief", 2027, np.array([3_000.0]))
        got += ["reset27", a(), a(s, 2027), a(s, 2026)]
        s.delete_arrays("loss_relief", 2027)
        got += ["deleted", a(), a(s, 2027)]
        s.apply_reform({"gov.hmrc.income_tax.allowances.trading_allowance": {"2025": 0}})
        got += ["reform", a()]
        got += ["2006", a(s, 2006), a(s, 2225)]
        return got

    out.append(show("changes", go))
    for v in (-5_000, 0, 1e-3, 0.01, 1, 33_333.33, 1e9):
        q = {**P, "trading_loss": {2025: v}, "employment_income": {2025: 0}}
        out.append(show(f"loss {v}", lambda: vals(Simulation(situation=home({"ann": q})), ("loss_relief", 2026), ("loss_relief", 2028))))
        q = {k: x for k, x in P.items() if k != "trading_loss"}
        q["loss_relief"] = {2025: v}
        out.append(show(f"open {v}", lambda: vals(Simulation(situation=home({"ann": q})), ("loss_relief", 2026), ("loss_relief", 2028), ("taxable_self_employment_income", 2025))))
    # body examples
    X = {"age": {2025: 40}, "employment_income": {2025: 40_000, 2026: 40_000}, "trading_loss": {2025: 10_000}}
    out.append(show("body1", lambda: vals(Simulation(situation=home({"a": X})), (G, 2025), (G, 2026), ("loss_relief", 2026), ("income_tax", 2026))))
    Y = {"age": {2025: 40}, "employment_income": {2025: 0, 2026: 30_000}, "self_employment_income": {2025: 0, 2026: 5_000}, "trading_loss": {2025: 5_000}}
    out.append(show("body2", lambda: vals(Simulation(situation=home({"a": Y})), ("income_tax", 2026), ("loss_relief", 2027), ("trading_allowance_deduction", 2026))))
    for st in ("CLAIMANT", None):
        for allowance in (1_000, 3_000):
            Z = dict(Y)
            if st:
                Z["trading_allowance_claim_status"] = {2025: st, 2026: st}
            out.append(show(f"body3 {st} {allowance}", lambda: vals(Simulation(situation=home({"a": Z}), reform={"gov.hmrc.income_tax.allowances.trading_allowance": {"2026": allowance}}), ("income_tax", 2026), ("loss_relief", 2027), ("taxable_self_employment_income", 2026))))
    # misc-income allowance year
    M = {"age": {2025: 40}, "employment_income": {2025: 0}, "trading_loss": {2025: 500}, "miscellaneous_income": {2025: 900}}
    out.append(show("misc", lambda: vals(Simulation(situation=home({"a": M})), ("uses_trading_allowance", 2025), ("loss_relief", 2026))))
    N = {"age": {2005: 30}, "trading_loss": {2003: 5_000}, "employment_income": {2026: 30_000}}
    out.append(show("2003", lambda: vals(Simulation(situation=home({"a": N})), ("loss_relief", 2026), ("income_tax", 2026))))
    for y in (2006, 2007, 2009, 2013, 2014):
        N = {"age": {y: 30}, "trading_loss": {y: 5_000}, "trading_allowance_deduction": {y: 0}, "miscellaneous_income_trading_allowance_deduction": {y: 0}, "employment_income": {y: 1_000}}
        out.append(show(f"old {y}", lambda: vals(Simulation(situation=home({"a": N, "b": {"age": {y: 70}, "employment_income": {y: 0}}})), ("loss_relief", y + 1))))
        out.append(show(f"old {y} relief 0", lambda: vals(Simulation(situation=home({"a": {**N, G: {y: 0}}})), ("loss_relief", y + 1))))
    raise AssertionError("\n" + "\n".join(out))
