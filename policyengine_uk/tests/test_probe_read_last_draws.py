"""Throwaway: made-up people only. Always fails, to print its figures."""
import collections
import os
import time
import numpy as np
import pandas as pd
import pytest
import warnings
from policyengine_core.simulations import Simulation as CoreSimulation
from policyengine_uk import Microsimulation
from policyengine_uk.data import UKMultiYearDataset, UKSingleYearDataset
from policyengine_uk.system import system

B, N, A = COMPS = ("basic_state_pension", "new_state_pension", "additional_state_pension")
U = "state_pension_uses_split"
KEY = "policyengine_uk.data_year"
OUT = (*COMPS, "state_pension", "overlapping_state_pension",
       "carer_support_payment_overlapping_state_pension", "carers_allowance", "carer_support_payment")
P = "gov.dwp.state_pension."


def rate(kind, year):
    return float(getattr(system.parameters.gov.dwp.state_pension, f"{kind}_state_pension").amount(year) or 0)


def data(rng, year, n_house=9):
    rows, houses = [], []
    bu = 0
    for h in range(n_house):
        region = ["LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND"][h % 4]
        houses.append(dict(household_id=h, household_weight=1.0, region=region, tenure_type="OWNED_OUTRIGHT", rent=0.0, council_tax=0.0))
        for _ in range(rng.integers(1, 3)):
            for _ in range(rng.integers(1, 3)):
                male = bool(rng.integers(2))
                full = rate(rng.choice(["basic", "new"]), year) or rate("basic", year)
                weekly = rng.choice([0, .25, full, full + .01, full - .01, full + .25, 160, 200, 200.25, rng.uniform(1, 400)])
                rows.append(dict(person_id=len(rows), person_benunit_id=bu, person_household_id=h,
                                 age=int(rng.choice([45, 63, 65, 66, 67, 70, 74, 75, 79, 80, 81, 85, 95])),
                                 gender="MALE" if male else "FEMALE", months_since_last_birthday=3,
                                 state_pension_reported=weekly * 52))
            bu += 1
    person = pd.DataFrame(rows)
    def make(person):
        return UKMultiYearDataset(datasets=[UKSingleYearDataset(person=person, benunit=pd.DataFrame(dict(benunit_id=np.arange(bu))), household=pd.DataFrame(houses), fiscal_year=year)])
    first = Microsimulation(dataset=make(person))
    kind = np.asarray(first.calculate("state_pension_type", year)).astype(str)
    net = np.asarray(first.calculate("state_pension_reported_excluding_age_addition", year), dtype=float) / 52
    cap = np.where(kind == "BASIC", rate("basic", year), np.where(kind == "NEW", rate("new", year), 0))
    part = rng.choice([0, .5, 1, .37, .75], len(person))
    flat = part * np.minimum(net, cap)
    has = (kind != "NONE") & (rng.random(len(person)) < .85) & (cap > 0)
    person["state_pension_flat_share"] = np.where(has, flat / np.where(cap > 0, cap, 1), 0)
    person["state_pension_addon_weekly_base"] = np.where(has, net - flat, 0)
    person["state_pension_split_type"] = np.where(has, kind, "NOT_SUPPLIED")
    return make(person), kind


def val(sim, name, year):
    return np.asarray(sim.calculate(name, year)).astype(float).copy()


def frame(d):
    return pd.DataFrame({f"{n}__{w}": a for n, ps in d.items() for w, a in ps.items()})


def reforms(rng, year):
    s = f"{year + int(rng.integers(0, 2))}-01-01.2100-12-31"
    k = rng.choice(["basic", "new"])
    return {
        "none": None,
        "rate": {f"{P}{k}_state_pension.amount": {s: float(rng.choice([0, 100, 150, 250]))}},
        "both": {f"{P}{x}_state_pension.amount": {s: 230.0} for x in ("basic", "new")},
        "tiny": {f"{P}{k}_state_pension.amount": {s: round(rate(k, year) + .01, 2)}},
        "abolish": {"gov.contrib.abolish_state_pension": True},
        "cec": {"gov.contrib.cec.state_pension_increase": .1},
        "age": {f"{P}age.male.age": {s: 72 * 12}},
        "agead": {f"{P}age_addition.amount": {s: 5.0}},
        "cpi": {"gov.economic_assumptions.indices.september_cpi_uprating": {f"{year+1}-01-01.2100-12-31": 3.0}},
        "inactive": {f"{P}new_state_pension.active": {s: False}},
    }


def run(seed):
    rng = np.random.default_rng(3241_000 + seed)
    year = int(rng.choice([2015, 2016, 2017, 2019, 2021, 2023, 2024, 2025, 2026]))
    ds, kind = data(rng, year)
    n = len(kind)
    years = [year, year + 1, year + 2]
    award = rng.choice([0, 3000, 9000, 15000], n).astype(float)

    def new(reform=None, frame_=None):
        s = Microsimulation(dataset=ds if frame_ is None else frame_, reform=reform)
        if frame_ is None:
            s.drop_computed_arrays()
            for v in ("carers_allowance_pre_overlap", "carer_support_payment_pre_overlap"):
                for y in years:
                    s.set_input(v, y, award)
        return s

    original = new()
    state = str(rng.choice(["one", "one", "all", "full"]))
    export_years = [y for y in years if rng.random() < .6] or [year]
    names = {"one": [str(rng.choice(COMPS))], "all": list(COMPS), "full": ["household_net_income"]}[state]
    for y in export_years:
        for nm in names:
            original.calculate(nm, y)
    out, tag = [], f"s{seed} y{year} {state} exp{[y - year for y in export_years]} {','.join(x[:3] for x in names)}"
    fr = original.to_input_dataframe(include_computed_variables=True)
    dc = frame(original.to_input_dict(include_computed_variables=True))
    mdc = frame({k: v for k, v in CoreSimulation.to_input_dict(original, include_computed_variables=True).items() if k != U})
    for d in (dc, mdc):
        d.attrs[KEY] = year
    mfr = fr.drop(columns=[c for c in fr if c.startswith(U)])
    pairs = {"F": (fr, mfr), "D": (dc, mdc)}
    base = {(v, y): val(original, v, y) for v in OUT for y in years}
    rf = reforms(rng, year)
    picks = ["none"] + list(rng.choice([k for k in rf if k != "none"], 3, replace=False))
    for name in picks:
        fresh = new(rf[name])
        want = {(v, y): val(fresh, v, y) for v in OUT for y in years}
        for ex, (c, m) in pairs.items():
            got, old = new(rf[name], c.copy()), new(rf[name], m.copy())
            compare(out, f"{ex} {name}", got, old, want, years, OUT, tag, export_years, rf[name])
    # An edit after the reload, for some of the people, in one exported year.
    y = int(rng.choice(export_years))
    comp = str(rng.choice(COMPS))
    who = rng.random(n) < .5
    base2 = {nm: val(original, nm, y) for nm in COMPS}
    amount = np.where(who, rng.choice([0, 1000, 5000, 9000], n), base2[comp])
    moved = np.abs(amount - base2[comp]) > .02
    fresh = new()
    for nm in COMPS:
        fresh.set_input(nm, y, amount if nm == comp else base2[nm])
    want = {(v, w): np.where(moved & (w == y), val(fresh, v, w), base[v, w]) for v in OUT for w in years}
    for ex, (c, m) in pairs.items():
        for how in ("frame", "set", "after"):
            sims = []
            for f in (c.copy(), m.copy()):
                if how == "frame":
                    f[f"{comp}__{y}"] = amount
                s = new(None, f)
                if how == "after":
                    [s.calculate(v, y) for v in OUT]
                if how != "frame":
                    s.set_input(comp, y, amount)
                sims.append(s)
            compare(out, f"{ex} edit-{how}", *sims, want, years, OUT, tag, export_years, comp)
    return out


def compare(out, label, got, old, want, years, names, tag, export_years, detail):
    for v in names:
        for y in years:
            g = o = None
            try:
                o = val(old, v, y)
            except Exception as e:
                o = e
            try:
                g = val(got, v, y)
            except Exception as e:
                g = e
            w = want[v, y]
            if isinstance(g, Exception) or isinstance(o, Exception):
                out.append((label, v, "ERR", type(g).__name__, type(o).__name__, str(g)[:90], tag))
                continue
            gg, go = np.abs(g - w), np.abs(o - w)
            out.append((label, v, "gap", int((gg > .05).sum()), int((go > .05).sum())))
            for i in np.flatnonzero(gg > go + .05):
                out.append((label, v, "WORSE", round(float(w[i]), 2), round(float(o[i]), 2), round(float(g[i]), 2), f"{tag} p{i} yr{y} in{y in export_years} {detail}"))


@pytest.mark.parametrize("chunk", range(4))
def test_draws(chunk):
    c, worse, shown, errs = collections.Counter(), collections.Counter(), {}, []
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        start, done = time.time(), 0
        for seed in range(200 + chunk * 40, 240 + chunk * 40):
            if time.time() - start > 800:
                break
            done += 1
            try:
                rows = run(seed)
            except Exception as e:
                import traceback
                errs.append(f"seed {seed} {type(e).__name__} {str(e)[:120]} {traceback.format_exc()[-300:]!r}")
                continue
            for r in rows:
                if r[2] == "gap":
                    c[r[0].split()[0], r[0].split()[1], "chg"] += r[3]
                    c[r[0].split()[0], r[0].split()[1], "main"] += r[4]
                elif r[2] == "WORSE":
                    if r[0].startswith("D") and " one exp" in r[6] and "edit" not in r[0] and "none" not in r[0]:
                        worse["KNOWN partial dictionary + reform"] += 1
                        continue
                    worse[r[0], r[1][:26]] += 1
                    shown.setdefault(r[0], r)
                else:
                    errs.append(str(r))
    lab = sorted({k[:2] for k in c})
    text = [f"@@{chunk} seeds {done} gaps chg/main " + " ".join(f"{a}{b}:{c[a, b, 'chg']}/{c[a, b, 'main']}" for a, b in lab)]
    text.append("worse " + str(dict(worse))[:390] + f" errs {len(errs)}")
    text += [str(v)[:390] for v in list(shown.values())[:5]]
    text += [e[:170] for e in errs[:3]]
    pytest.fail("\n".join(text), pytrace=False)
