"""Throwaway: made-up people only. Always fails, to print its figures. Runs on main too."""
import hashlib
import time
import warnings
import numpy as np
import pandas as pd
import pytest
from policyengine_uk import Microsimulation, Simulation
from policyengine_uk.data import UKMultiYearDataset
from policyengine_uk.tests.test_probe_read_last_draws import A, B, COMPS, KEY, N, OUT, P, U, compare, data, frame, reforms, run, val
from policyengine_uk.tests.test_state_pension_components import year_dataset
from policyengine_uk.tests.test_state_pension_legal_split import pensioner

pytestmark = pytest.mark.filterwarnings("ignore")
ALLOW = "carers_allowance_pre_overlap"


def dig(arrays):
    h = hashlib.sha256()
    for a in arrays:
        h.update(np.round(np.asarray(a, dtype=float), 3).tobytes())
    return h.hexdigest()[:8]


def end(lines):
    pytest.fail("\n".join("@@ " + str(x)[:380] for x in lines), pytrace=False)


def carers(people, split=None, year=2024, award=9000, reform=None):
    ds = year_dataset(people, year, person_inputs=split or {})
    s = Microsimulation(dataset=UKMultiYearDataset(datasets=[ds]), reform=reform)
    s.drop_computed_arrays()
    for y in range(year, year + 3):
        s.set_input(ALLOW, y, [award] * len(people))
    return s


SPLIT = {"state_pension_flat_share": [.5, .75], "state_pension_addon_weekly_base": [75.25, 72.875], "state_pension_split_type": ["BASIC", "BASIC"]}
TWO = [pensioner(75, 160), pensioner(75, 200)]


def ddict(s):
    f = frame(s.to_input_dict(include_computed_variables=True))
    return f


def cframe(s):
    return s.to_input_dataframe(include_computed_variables=True)


def attempt(out, label, f):
    try:
        out.append(f"{label} {f()}")
    except Exception as e:
        out.append(f"{label} !{type(e).__name__} {str(e)[:90]}")


def show(s, names, y=2024):
    r = []
    for n in names:
        try:
            r.append(f"{n[:9]}={[round(float(x), 2) for x in val(s, n, y)]}")
        except Exception as e:
            r.append(f"{n[:9]}!{type(e).__name__}:{str(e)[:50]}")
    return " ".join(r)


def test_no_export_digests():
    out = []
    for seed in range(8):
        rng = np.random.default_rng(777 + seed)
        year = [2015, 2016, 2018, 2020, 2022, 2024, 2025, 2026][seed % 8]
        ds, _ = data(rng, year, 6)
        rf = reforms(rng, year)
        row = []
        for k in ("none", "rate", "age", "cpi"):
            s = Microsimulation(dataset=ds, reform=rf[k])
            row.append(dig([val(s, v, y) for v in OUT + ("household_net_income", "pension_credit") for y in (year, year + 1, year + 3)]))
        row.append(dig([s.to_input_dataframe().select_dtypes("number").to_numpy()]))
        out.append(f"noexp {seed} {year} " + " ".join(row))
    end(out)


def test_partial_dictionary_then_a_new_rate():
    """No split: one component calculated, then the pension the person has gets a new rate."""
    out = []
    people = [pensioner(68, 230), pensioner(75, 200)]
    for first in COMPS:
        for kind, amount in (("new", 300), ("basic", 250), ("new", 0)):
            rf = {f"{P}{kind}_state_pension.amount": {"2024-01-01.2100-12-31": amount}}
            s = carers(people)
            val(s, first, 2024)
            for nm, ex in (("D", ddict), ("F", cframe)):
                r = Microsimulation(dataset=ex(s), reform=rf)
                out.append(f"part {first[:5]} {kind}{amount} {nm} " + show(r, ("state_pension", "overlapping_state_pension", "carers_allowance")))
            out.append(f"part {first[:5]} {kind}{amount} fresh " + show(carers(people, reform=rf), ("state_pension", "overlapping_state_pension", "carers_allowance")))
    end(out)


def test_sides():
    out = []
    names = ("state_pension", "overlapping_state_pension", "carers_allowance")
    s = carers(TWO, SPLIT)
    val(s, A, 2024)
    for nm, ex in (("D", ddict), ("F", cframe)):
        f = ex(s)
        r = Microsimulation(dataset=f)
        RF = {f"{P}basic_state_pension.amount": {"2024-01-01.2100-12-31": 100}}
        attempt(out, f"{nm} plain", lambda: show(r, names))
        def after_income():
            w = carers(TWO, SPLIT)
            w.calculate("household_net_income", 2024)
            return show(Microsimulation(dataset=ex(w)), names)
        attempt(out, f"{nm} after income", after_income)
        attempt(out, f"{nm} branch", lambda: show(r.get_branch("x"), names))
        attempt(out, f"{nm} mtr", lambda: show(Microsimulation(dataset=ex(s)), ("marginal_tax_rate", "household_net_income")))
        attempt(out, f"{nm} mtr orig", lambda: show(carers(TWO, SPLIT), ("marginal_tax_rate", "household_net_income")))
        r2 = Microsimulation(dataset=ex(s), reform=RF)
        attempt(out, f"{nm} baseline", lambda: show(r2.baseline, names) + " reform " + show(r2, names))
        r3 = Microsimulation(dataset=ex(s))
        attempt(out, f"{nm} apply_reform", lambda: (r3.apply_reform(RF), show(r3, names))[1])
        r4 = Microsimulation(dataset=ex(s))
        attempt(out, f"{nm} calc then report", lambda: (r4.calculate("overlapping_state_pension", 2024), r4.set_input("state_pension_reported", 2024, [10400, 5200]), show(r4, names))[2])
        attempt(out, f"{nm} delete addl", lambda: (r4.delete_arrays(A), show(r4, (*names, A)))[1])
        attempt(out, f"{nm} delete all", lambda: ([r4.delete_arrays(c) for c in COMPS], show(r4, (*names, A)))[1])
        try:
            d = s.to_input_dict(include_computed_variables=True)
            out.append("dict direct " + show(Microsimulation(dataset=d), names))
        except Exception as e:
            out.append(f"dict direct {type(e).__name__} {str(e)[:80]}")
    rng = np.random.default_rng(5)
    ds, _ = data(rng, 2024, 30)
    o = Microsimulation(dataset=ds)
    val(o, "carers_allowance", 2024)
    r = Microsimulation(dataset=cframe(o))
    try:
        sub = r.subsample(8, seed="a")
        hid = np.asarray(sub.calculate("person_id", 2024))
        full = dict(zip(np.asarray(o.calculate("person_id", 2024)), val(o, "overlapping_state_pension", 2024)))
        got = val(sub, "overlapping_state_pension", 2024)
        out.append(f"subsample n={len(hid)} worst gap {max(abs(full[i] - g) for i, g in zip(hid, got)):.3f}")
    except Exception as e:
        out.append(f"subsample {type(e).__name__} {str(e)[:120]}")
    end(out)


def test_situations_and_errors():
    out = []
    def sit(year, **more):
        me = {"age": {str(year): 75}, "state_pension_reported": {str(year): 10400}, ALLOW: {str(year): 9000}}
        me.update({k: {str(year): v} for k, v in more.items()})
        return {"people": {"p": me, "q": {"age": {str(year): 40}}}, "benunits": {"b": {"members": ["p", "q"]}}, "households": {"h": {"members": ["p", "q"]}}}
    full = {"state_pension_flat_share": .75, "state_pension_addon_weekly_base": 72.875, "state_pension_split_type": "BASIC"}
    cases = {
        "plain": {}, "split": full, "supplied": {B: 5000}, "both": {B: 5000, **full},
        "share only + comp": {B: 5000, "state_pension_flat_share": .5}, "share 2 + comp": {B: 5000, **full, "state_pension_flat_share": 2},
        "neg report + comp": {A: 10, "state_pension_reported": -100}, "neg comp": {B: -50}, "zero comp": {B: 0}, "nan": {A: float("nan")},
    }
    for year in (1990, 2003, 2008, 2009, 2012, 2014, 2015, 2024, 2060):
        for c, more in cases.items():
            if year not in (2012, 2024) and c not in ("plain", "supplied", "both", "neg comp"):
                continue
            row = [f"sit {year} {c}:"]
            for nm, ex in (("D", ddict), ("F", cframe)):
                try:
                    s = Simulation(situation=sit(year, **more))
                    try:
                        s.calculate(A if "comp" not in c else "age", year)
                    except Exception as e:
                        row.append(f"calc!{type(e).__name__}")
                    f = ex(s)
                    for c, ids in (("person_id", [0, 1]), ("person_benunit_id", [0, 0]), ("person_household_id", [0, 0]), ("benunit_id", [0, 0]), ("household_id", [0, 0])):
                        f = f[[k for k in f if not k.startswith(c + "__")]].assign(**{f"{c}__{year}": ids})
                    r = Simulation(dataset=f)
                    row.append(nm + "".join(str(int(any(k.startswith(x) for k in f))) for x in COMPS) + " " + show(r, ("state_pension", "overlapping_state_pension"), year))
                except Exception as e:
                    row.append(f"{nm}!{type(e).__name__}:{str(e)[:40]}")
            out.append(" ".join(row))
    end(out)


@pytest.mark.parametrize("part", range(3))
def test_dictionary_of_the_wrong_year(part):
    """Something of the year before the data is calculated first."""
    out, gaps = [], {}
    for seed in range(part * 5, part * 5 + 5):
        rng = np.random.default_rng(99 + seed)
        year = int(rng.choice([2016, 2018, 2021, 2024, 2025]))
        ds, _ = data(rng, year)
        o = Microsimulation(dataset=ds)
        o.drop_computed_arrays()
        n = len(val(o, "age", year))
        aw = rng.choice([0, 3000, 9000], n).astype(float)
        for y in range(year, year + 3):
            o.set_input(ALLOW, y, aw)
        val(o, "is_SP_age", year - 1)
        for y in (year, year + 2):
            for nm in [str(rng.choice(COMPS))] if seed % 2 else COMPS:
                val(o, nm, y)
        for nm, ex in (("D", ddict), ("F", cframe)):
            r = Microsimulation(dataset=ex(o))
            for v in (*COMPS, "state_pension", "overlapping_state_pension", "carers_allowance"):
                for y in (year, year + 1, year + 2):
                    try:
                        g = np.abs(val(r, v, y) - val(o, v, y))
                        k = f"{nm} {v[:6]}+{y - year}"
                        a, b = gaps.get(k, (0, 0))
                        gaps[k] = a + int((g > .05).sum()), max(b, round(float(g.max()), 2))
                    except Exception as e:
                        out.append(f"{nm} {v} {type(e).__name__} {str(e)[:80]}")
    end([f"wrong{part} " + " ".join(f"{k}:{v[0]}/{v[1]}" for k, v in list(gaps.items())[i:i + 9]) for i in range(0, len(gaps), 9)] + out[:4])


def test_speed():
    rng = np.random.default_rng(8)
    ds, _ = data(rng, 2024, 1500)
    o = Microsimulation(dataset=ds)
    val(o, A, 2024)
    f = cframe(o)
    r = Microsimulation(dataset=f)
    r.calculate("state_pension", 2024)
    t = time.time(); val(r, "overlapping_state_pension", 2024); a = time.time() - t
    t = time.time(); o.to_input_dict(include_computed_variables=True); b = time.time() - t
    end([f"speed n={len(f)} overlap {a:.2f}s dict {b:.2f}s"])
