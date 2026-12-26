"""Throwaway: hand sums from SI 2009/470 regs 3, 21A, 21AA, 21AB, Sch 1A; and ways an entry is stored."""
import copy, io, math, pickle, warnings
import numpy as np
import pandas as pd
import pytest
from policyengine_uk import Microsimulation, Simulation
from policyengine_uk.data import UKMultiYearDataset, UKSingleYearDataset
from policyengine_uk.system import system

Q = "is_in_plan_2_course_period"
R = "student_loan_interest_rate"
G = system.parameters.gov
# RPI to March before each 1 September, in per cent (ONS CZBH): the rate from September of the year.
RPI = {2014: 2.5, 2015: 0.9, 2016: 1.6, 2017: 3.1, 2018: 3.3, 2019: 2.4, 2020: 2.6, 2021: 1.5, 2022: 9.0, 2023: 13.5, 2024: 4.3, 2025: 3.2, 2026: 4.1}
L = {2016: 21000, 2017: 21000, 2018: 25000, 2019: 25725, 2020: 26575, 2021: 27295, 2022: 27295, 2023: 27295, 2024: 27295, 2025: 28470, 2026: 29385, 2027: 29385, 2028: 29385, 2029: 29385}
H = {2016: 41000, 2017: 41000, 2018: 45000, 2019: 46305, 2020: 47835, 2021: 49130, 2022: 49130, 2023: 49130, 2024: 49130, 2025: 51245, 2026: 52885, 2027: 52885, 2028: 52885, 2029: 52885}
g29 = float(G.economic_assumptions.yoy_growth.obr.rpi("2029-01-01"))
L[2030] = 5 * math.ceil(29385 * (1 + g29) / 5)
H[2030] = 5 * math.ceil(52885 * (1 + g29) / 5)
L[2015], H[2015] = 21000, 41000


def rpi(y):
    return RPI[y] if y in RPI else 100 * max(0, float(G.economic_assumptions.yoy_growth.obr.rpi(f"{y}-01-01")))


def law(year, pay, in_course):
    lo, hi = L[year], H[year]
    if in_course:
        extra = 3.0
    elif year == 2015:
        extra = 0.0
    else:
        extra = 0.0 if pay <= lo else (3.0 if pay > hi else 3 * (pay - lo) / (hi - lo))
    total = 0.0
    for k in range(12):
        y, m = (year, 4 + k) if k < 9 else (year + 1, k - 8)
        ay = y if m >= 9 else y - 1
        r = rpi(ay) + extra
        if (2026, 9) <= (y, m) <= (2027, 8) and (in_course or pay > lo):
            r = min(r, 6.0)
        day = f"{y}-{m:02d}-15"
        cap = 100 * float(G.hmrc.student_loans.interest_rates.market_rate_cap(day))
        trig = 100 * float(G.hmrc.student_loans.interest_rates.market_rate_cap_trigger(day))
        if r - cap >= trig - 1e-9:
            r = min(r, cap)
        total += r
    return total / 12


def sim(year, rows, reform=None):
    people = {str(i): {k: {year: v} for k, v in row.items()} for i, row in enumerate(rows)}
    groups = {k: {"members": [k]} for k in people}
    return Simulation(situation=dict(people=people, benunits=groups, households=copy.deepcopy(groups)), reform=reform)


def b(pay, **k):
    return {"age": 30, "student_loan_plan": "PLAN_2", "taxable_employment_income": pay, **k}


def show(lines):
    pytest.fail("\n".join("Z " + str(x) for x in lines))


@pytest.mark.parametrize("year", range(2015, 2031))
def test_hand_sums(year):
    rng = np.random.default_rng(year)
    lo, hi = L[year], H[year]
    pays = [0, 1, lo - 1, lo - 0.01, lo, lo + 0.01, lo + 1, (lo + hi) / 2, hi - 1, hi - 0.01, hi, hi + 0.01, hi + 1, 44268, 44269, 60000, 100000]
    pays += [round(float(x), 2) for x in rng.uniform(0, 70000, 60)]
    rows, want = [], []
    for p in pays:
        for a in (True, False):
            rows.append(b(p, **{Q: a})); want.append(law(year, p, a))
    s = sim(year, rows + [b(p) for p in pays])
    got = 100 * np.array(s.calculate(R, year), dtype=float)
    n = len(rows)
    diff = np.abs(got[:n] - want)
    main = got[n:].repeat(2)
    worse = np.abs(got[:n] - want) - np.abs(main - want)
    i = int(diff.argmax()); j = int(worse.argmax())
    show([f"H{year} n{n} L{lo} H{hi} maxdiff {diff.max():.2e} at {pays[i//2]} yes={i%2==0}; further than unanswered by {worse.max():.2e} at {pays[j//2]} yes={j%2==0}; no-minus-main {(got[1:n:2]-got[n:]).min():+.4f}..{(got[1:n:2]-got[n:]).max():+.4f} yes {(got[0:n:2]-got[n:]).min():+.4f}..{(got[0:n:2]-got[n:]).max():+.4f}"])


def test_law_forks():
    out = []
    for year, pay in ((2025, 49130), (2025, 40000), (2026, 43480.70), (2030, 45000), (2015, 25000), (2017, 35000)):
        r = 100 * np.array(sim(year, [b(pay), b(pay, **{Q: True}), b(pay, **{Q: False})]).calculate(R, year), dtype=float)
        out.append(f"F{year} {pay}: blank {r[0]:.6f} yes {r[1]:.6f} no {r[2]:.6f}; RPI+3 by law {law(year, pay, True):.6f}; RPI alone {law(year, 0, False):.6f}")
    r = 100 * np.array(sim(2025, [b(8000), b(8000, **{Q: True})]).calculate(R, 2025), dtype=float)
    out.append(f"F student 8,000 in 2025: blank {r[0]:.6f} yes {r[1]:.6f}")
    # the documentation's own example
    for a in (True, False, None):
        g = {"age": {2025: 22}, "student_loan_plan": {2025: "PLAN_2"}, "employment_income": {2025: 25_000}}
        if a is not None:
            g[Q] = {2025: a}
        s = Simulation(situation={"people": {"graduate": g}, "benunits": {"b": {"members": ["graduate"]}}, "households": {"h": {"members": ["graduate"]}}})
        out.append(f"F docs {a}: {100*float(s.calculate(R, 2025)[0]):.6f}")
    # description: £23,000 pay and £500 interest in 2016-17
    r = 100 * np.array(sim(2016, [{"age": 30, "student_loan_plan": "PLAN_2", "employment_income": 23000, "savings_interest_income": 500, Q: False}]).calculate(R, 2016), dtype=float)
    out.append(f"F 23,000+500 2016 no: {r[0]:.6f}")
    show(out)


def data(q, year=2025, **extra):
    n = 3
    p = dict(person_id=[1, 2, 3], person_benunit_id=[1, 2, 3], person_household_id=[1, 1, 2], age=[30, 31, 32],
             employment_income=[40000.0] * n, student_loan_plan=["PLAN_2"] * n)
    if q is not None:
        p[Q] = q
    return UKSingleYearDataset(person=pd.DataFrame(p), benunit=pd.DataFrame({"benunit_id": [1, 2, 3]}),
        household=pd.DataFrame(dict(household_id=[1, 2], household_weight=[1.0, 1.0], region=["WALES", "SCOTLAND"], tenure_type=["RENT_PRIVATELY"] * 2, rent=[9000.0] * 2, council_tax=[1500.0] * 2)), fiscal_year=year)


def rr(s, year=2025):
    return " ".join(f"{100*float(x):.5f}" for x in np.array(s.calculate(R, year)))


def attempt(out, name, f):
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            out.append(f"S {name}: {f()}")
    except Exception as e:  # noqa
        out.append(f"S {name}: {type(e).__name__} {str(e)[:150]}")


def pickled(ds):
    t = [pickle.loads(pickle.dumps(x)) for x in (ds.person, ds.benunit, ds.household)]
    return UKSingleYearDataset(person=t[0], benunit=t[1], household=t[2], fiscal_year=int(ds.time_period))


def test_storage():
    out = []
    want = f"{law(2025,40000,True):.5f} {law(2025,40000,False):.5f} blank"
    out.append("S expected " + want)
    base = lambda q: Simulation(dataset=data(q))
    attempt(out, "dataset none", lambda: rr(base(None)))
    attempt(out, "dataset 1,0,-1", lambda: rr(base([1, 0, -1])))
    attempt(out, "dataset float", lambda: rr(base([1.0, 0.0, -1.0])))
    attempt(out, "dataset 1,0,nan", lambda: rr(base([1.0, 0.0, np.nan])))
    attempt(out, "dataset T,F,None", lambda: rr(base([True, False, None])))
    attempt(out, "dataset T,F,F bool", lambda: rr(base([True, False, False])))
    s = base([1, 0, -1])
    attempt(out, "later years", lambda: " / ".join(rr(s, y) for y in (2026, 2027, 2030)))
    n = base(None)
    attempt(out, "later years, none", lambda: " / ".join(rr(n, y) for y in (2026, 2027, 2030)))
    attempt(out, "clone", lambda: rr(s.clone()))
    attempt(out, "clone of clone, fresh", lambda: rr(base([1, 0, -1]).clone().clone()))
    attempt(out, "branch", lambda: rr(base([1, 0, -1]).get_branch("x")))
    attempt(out, "branch of branch clone_system", lambda: rr(base([1, 0, -1]).get_branch("x", clone_system=True).get_branch("y")))
    attempt(out, "exported", lambda: rr(Simulation(dataset=UKSingleYearDataset.from_simulation(s, 2025))))
    attempt(out, "exported, pickled", lambda: rr(Simulation(dataset=pickled(UKSingleYearDataset.from_simulation(s, 2025)))))
    attempt(out, "exported for 2026", lambda: rr(Simulation(dataset=UKSingleYearDataset.from_simulation(s, 2026)), 2026))
    def later():
        t = base(None); t.set_input(Q, 2025, np.array([1, 0, -1])); return t
    attempt(out, "set_input", lambda: rr(later()))
    attempt(out, "set_input after a calculation", lambda: (lambda t: (rr(t), t.set_input(Q, 2025, np.array([1, 0, -1])), rr(t))[::2])(base(None)))
    attempt(out, "set_input, exported, pickled", lambda: rr(Simulation(dataset=pickled(UKSingleYearDataset.from_simulation(later(), 2025)))))
    attempt(out, "set_input bool", lambda: (lambda t: (t.set_input(Q, 2025, np.array([True, False, False])), rr(t))[1])(base(None)))
    attempt(out, "deleted", lambda: (lambda t: (t.delete_arrays(Q), rr(t))[1])(later()))
    attempt(out, "branch input over parent", lambda: (lambda t: (lambda k: (k.set_input(Q, 2025, np.array([-1, 1, 0])), rr(k), rr(t))[1:])(t.get_branch("z")))(base([1, 0, -1])))
    attempt(out, "microsim", lambda: rr(Microsimulation(dataset=data([1, 0, -1]))))
    attempt(out, "microsim reform+baseline", lambda: (lambda m: (rr(m), rr(m.baseline)))(Microsimulation(dataset=data([1, 0, -1]), reform={"gov.hmrc.student_loans.interest_rates.plan_2.post_course_upper_threshold": {"2025": 60000}})))
    attempt(out, "subsample", lambda: (lambda m: (m.subsample(n=50, seed=1), rr(m))[1])(Microsimulation(dataset=data([1, 0, -1]))))
    attempt(out, "multi-year", lambda: (lambda m: rr(m, 2025) + " / " + rr(m, 2026))(Simulation(dataset=UKMultiYearDataset(datasets=[data([1, 0, -1], 2025), data([0, -1, 1], 2026)]))))
    attempt(out, "frame", lambda: (lambda f: rr(Simulation(dataset=f)))(s.to_input_dataframe()))
    situ = dict(people={k: {"age": {2025: 30}, "student_loan_plan": {2025: "PLAN_2", 2026: "PLAN_2"}, "employment_income": {2025: 40000, 2026: 40000}} for k in "abc"},
                benunits={k: {"members": [k]} for k in "abc"}, households={"h": {"members": list("abc")}})
    situ["people"]["a"][Q] = {2025: 1}; situ["people"]["b"][Q] = {2025: 0}
    attempt(out, "household, blank third", lambda: (lambda t: rr(t) + " / " + rr(t, 2026))(Simulation(situation=copy.deepcopy(situ))))
    situ["people"]["c"][Q] = {2025: None}
    attempt(out, "household, None third", lambda: rr(Simulation(situation=copy.deepcopy(situ))))
    situ["people"]["c"][Q] = {2025: -1}
    attempt(out, "household, -1 third", lambda: rr(Simulation(situation=copy.deepcopy(situ))))
    for r in ("upper_threshold", "post_course_upper_threshold", "additional_rate", "post_course_additional_rate", "course_period_additional_rate"):
        v = 70000 if "threshold" in r else 0.01
        attempt(out, "reform " + r, lambda: rr(Simulation(dataset=data([1, 0, -1]), reform={"gov.hmrc.student_loans.interest_rates.plan_2." + r: {"2025": v}})))
    show(out)
