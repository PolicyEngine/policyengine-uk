"""Throwaway reader's tables: households, made up only."""
import hashlib, pickle, random, warnings
import numpy as np, pandas as pd, pytest
from policyengine_core.data import Dataset
from policyengine_uk import Simulation
from policyengine_uk.data import UKMultiYearDataset, UKSingleYearDataset
from policyengine_uk.system import system
from policyengine_uk.scenarios.no_economic_assumptions import *
from policyengine_uk.scenarios import no_economic_assumptions as FLAT
FLAT = getattr(FLAT, "no_economic_assumptions", FLAT)

warnings.filterwarnings("ignore")
NATIONS = ["LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND", "SCOTLAND"]
W, HOME, C = "lifetime_isa_withdrawals", "lifetime_isa_withdrawals_towards_first_home", "lifetime_isa_withdrawal_charge"
PREG, FOOD, CONF, BABIES = "best_start_pregnancy_weeks", "best_start_foods_pregnancy_paid_weeks", "uc_is_in_pregnancy_or_post_confinement_period", "best_start_expected_babies"
PAY = "best_start_pregnancy_and_baby_payment"
SIX = [W, HOME, PREG, FOOD, CONF, BABIES]
OUT = SIX + [C, "best_start_foods", PAY, "uc_mif_applies", "universal_credit", "household_net_income", "gov_tax", "gov_spending", "gov_balance"]
YEARS = list(range(2015, 2033))


def fail(title, rows):
    out = []
    for r in rows:
        while len(r) > 380: out.append(r[:380]); r = "  " + r[380:]
        out.append(r)
    pytest.fail("\n".join([title] + out), pytrace=False)


def vals(sim, name, years):
    return [round(float(np.asarray(sim.calculate(name, y), dtype=float)[0]), 2) for y in years]


def homes(seed, entry_years, explicit, n=90):
    r = random.Random(seed); s = {"people": {}, "benunits": {}, "households": {}}; kinds = []
    def put(entries, name):
        d = dict(entries)
        if explicit:
            for y in YEARS: d.setdefault(y, system.variables[name].default_value)
        return d
    for h in range(n):
        mem = []
        for f in range(r.choice([1, 1, 2])):
            fam = []; trader = r.random() < .5
            for a in range(r.choice([1, 2])):
                p = f"p{h}_{f}_{a}"; fam.append(p)
                q = {"age": {2015: r.choice([17, 18, 19, 24, 25, 33, 49, 59, 60, 61])},
                     "employment_income": {2015: 0 if trader else r.choice([0, 0, 6000, 25000])},
                     "self_employment_income": {2015: r.choice([-500, 0, 4000, 9000]) if trader else 0}, "hours_worked": {2015: 1900 if trader else 0},
                     "lifetime_isa_payments": {2015: r.choice([0, 0, 1000, 4000, 5000])}}
                if trader: q["employment_status"] = {2015: "FT_SELF_EMPLOYED"}
                pick = lambda opts: {y: r.choice(opts) for y in entry_years}
                q[W] = put(pick([0, 0, 1, 4000, 20000, -100]), W); q[HOME] = put(pick([0, 0, 3000, 30000]), HOME)
                q[PREG] = put(pick([0, 0, 23, 24, 26, 40]), PREG); q[FOOD] = put(pick([0, 0, 10, 28, 60, -3]), FOOD); q[CONF] = put(pick([False, False, True]), CONF)
                q["lifetime_isa_first_time_buyer"] = {2015: r.random() < .5}; q["lifetime_isa_months_since_first_payment"] = {2015: r.choice([11, 12, 30])}
                s["people"][p] = q; kinds.append((h % 5, "trader" if trader else "other"))
            for c in range(r.choice([0, 0, 1])):
                p = f"c{h}_{f}_{c}"; fam.append(p); s["people"][p] = {"age": {2015: r.choice([0, 1, 5])}}
            s["benunits"][f"b{h}_{f}"] = {"members": fam, "would_claim_uc": {2015: True}, BABIES: put({y: r.choice([1, 1, 2, 3, 0]) for y in entry_years}, BABIES)}
            mem += fam
        s["households"][f"h{h}"] = {"members": mem, "region": {2015: NATIONS[h % 5]}, "rent": {2015: 5000}, "tenure_type": {2015: "RENT_PRIVATELY"}, "council_tax": {2015: 1000},
            "main_residential_property_purchased": {2015: r.choice([0, 450000, 450001])}, "main_residential_property_purchased_is_in_uk": {2015: True}, "main_residential_property_purchased_with_mortgage": {2015: True}}
    return s


@pytest.mark.parametrize("entry", [(2015,), (2017,), (2019,), (2023, 2025), (2026,), (2026, 2028)], ids=str)
def test_drawn(entry):
    """A blank year must read as a year with nothing entered."""
    rows = []
    for reform in (None, {"gov.hmrc.income_tax.allowances.personal_allowance.amount": 10_000}):
        a = Simulation(situation=homes(str(entry), entry, False), reform=reform); b = Simulation(situation=homes(str(entry), entry, True), reform=reform)
        cells, ex = [], []; h5 = np.array([NATIONS[i % 5] for i in range(90)]); lose = {}; big = 0
        for v in OUT:
            wrong = 0; hsh = hashlib.sha1(); h17 = hashlib.sha1()
            for y in YEARS:
                x, z = (np.round(np.asarray(t.calculate(v, y), dtype=float), 2) + 0.0 for t in (a, b))
                wrong += int((np.abs(x - z) > .02).sum()); (h17 if y == 2017 else hsh).update(z.astype(np.float32).tobytes())
                if v == "household_net_income":
                    d = x - z
                    for k in sorted(set(NATIONS)): lose[k] = lose.get(k, np.zeros(2, int)) + np.array([(d[h5 == k] > .02).sum(), (d[h5 == k] < -.02).sum()])
                    big = max(big, float(d.max()))
            cells.append(f"{v[-9:]}={wrong}"); ex.append(hsh.hexdigest()[:4] + "/" + h17.hexdigest()[:4])
        rows += [f"{'R' if reform else '-'} blank differs from entered nothing (person or home years): " + " ".join(cells), "  digests entered (other years/2017): " + " ".join(ex),
                 "  net income blank above/below: " + " ".join(f"{k[:5]}{tuple(int(i) for i in v)}" for k, v in lose.items()) + f" largest {big:.2f}"]
    fail(f"TABLE drawn {entry}", rows)


def ids(s):
    for v, x in (("person_id", 1), ("person_benunit_id", 1), ("person_household_id", 1), ("benunit_id", 1), ("household_id", 1)): s.set_input(v, 2026, np.array([x]))
    return s


def one(person=None, benunit=None, **home):
    return {"people": {"a": {"age": {2015: 25}, **(person or {})}}, "benunits": {"x": {"members": ["a"], "would_claim_uc": {2015: True}, **(benunit or {})}},
            "households": {"h": {"members": ["a"], "region": {2015: "SCOTLAND"}, "rent": {2015: 0}, "council_tax": {2015: 0}, **home}}}


def tables(cols, year, ids=(1, 2)):
    n = len(ids)
    p = pd.DataFrame({"person_id": list(ids), "person_benunit_id": [i * 10 for i in ids], "person_household_id": [i * 100 for i in ids], "age": [25] * n})
    b = pd.DataFrame({"benunit_id": [i * 10 for i in ids], "would_claim_uc": [True] * n})
    h = pd.DataFrame({"household_id": [i * 100 for i in ids], "household_weight": [1.0] * n, "region": ["SCOTLAND"] * n, "tenure_type": ["OWNED_OUTRIGHT"] * n, "rent": [0.0] * n, "council_tax": [0.0] * n})
    for k, v in cols.items(): (b if system.variables[k].entity.key == "benunit" else p)[k] = v
    return UKSingleYearDataset(person=p, benunit=b, household=h, fiscal_year=year)


def test_periods():
    Y = range(2025, 2032); rows = []
    def go(name, make, v=C, years=Y):
        try: rows.append(f"{name}: {vals(make(), v, years)}")
        except Exception as e: rows.append(f"{name}: {type(e).__name__} {str(e)[:110]}")
    def with_(*entries, order=None, situation=None):
        def make():
            s = Simulation(situation=situation or one())
            for p, x in entries: s.set_input(W, p, np.array([float(x)]))
            if order: vals(s, C, order)
            return s
        return make
    go("2026", with_((2026, 20000))); go("backwards", with_((2026, 20000), order=[2031, 2029, 2027]))
    go("day 2026-05-10", with_(("2026-05-10", 20000))); go("day:2026-01-01:60", with_(("day:2026-01-01:60", 20000))); go("day:2026-01-01:365", with_(("day:2026-01-01:365", 20000)))
    go("month 2026-11", with_(("2026-11", 20000))); go("month:2026-11:3", with_(("month:2026-11:3", 20000))); go("month:2026-01:24", with_(("month:2026-01:24", 20000)))
    go("year:2026-04", with_(("year:2026-04", 20000))); go("year:2026:3", with_(("year:2026:3", 20000))); go("eternity", with_(("ETERNITY", 20000)))
    go("Jan 0, Dec 20000", with_(("2026-01", 0), ("2026-12", 20000))); go("no year given", lambda: Simulation(situation={**one(), "people": {"a": {"age": 25, W: 20000}}}))
    go("negative", with_((2026, -20000))); go("two years", with_((2026, 20000), (2029, 8000))); go("future only", with_((2030, 20000)))
    def gone():
        s = with_((2026, 20000))(); vals(s, C, Y); s.delete_arrays(W, 2026); return s
    go("deleted after", gone)
    def late():
        s = with_((2026, 20000))(); vals(s, C, Y); s.set_input(W, 2025, np.array([4000.0])); return s
    go("earlier year set later", late)
    def twice(): s = with_((2026, 20000))(); vals(s, C, Y); s.set_input(W, 2026, np.array([4000.0])); return s
    go("same year set again", twice)
    go("clone", lambda: with_((2026, 20000), order=Y)().clone()); go("frame round trip", lambda: Simulation(dataset=ids(with_((2026, 20000), order=Y)()).to_input_dataframe()))
    go("frame round trip computed", lambda: Simulation(dataset=ids(with_((2026, 20000), order=Y)()).to_input_dataframe(include_computed_variables=True)))
    s = with_((2026, 20000), order=Y)(); rows.append("export columns: " + str([c for c in s.to_input_dataframe() if c.split("__")[0] in SIX]))
    months = []
    for m in ("2026-01", "2026-06", "2027-01", "2027-06"):
        for v in (W, CONF):
            t = Simulation(situation=one({W: {2026: 24000}, CONF: {2026: True}}))
            try: months.append(f"{m} {v[-9:]} {float(t.calculate(v, m)[0]):.0f}")
            except Exception as e: months.append(f"{m} {v[-9:]} {type(e).__name__}")
    rows.append("months read: " + "; ".join(months))
    go("abolished W from 2026", lambda: Simulation(situation=one({W: {2026: 20000}}), reform={"gov.abolitions.lifetime_isa_withdrawals": True}))
    fail("TABLE periods, charge 2025 to 2031 unless said", rows)


def test_data():
    Y = range(2023, 2036); rows = []
    def go(name, make, v=C, who=0):
        try:
            s = make(); rows.append(f"{name}: " + str([int(round(float(np.asarray(s.calculate(v, y), dtype=float)[who]))) for y in Y]))
        except Exception as e: rows.append(f"{name}: {type(e).__name__} {str(e)[:150]}")
    X = {W: [20000.0, 0.0], PREG: [26, 0], BABIES: [2, 1]}; Z = {W: [8000.0, 4000.0]}
    go("single 2023", lambda: Simulation(dataset=tables(X, 2023))); go("single 2026", lambda: Simulation(dataset=tables(X, 2026))); go("single 2026 payment", lambda: Simulation(dataset=tables(X, 2026)), PAY)
    M = lambda: UKMultiYearDataset(datasets=[tables(X, 2026), tables({}, 2027), tables(Z, 2028)])
    go("multi 26,28", lambda: Simulation(dataset=M())); go("multi 26,28 person 2", lambda: Simulation(dataset=M()), who=1); go("multi flat", lambda: Simulation(dataset=M(), scenario=FLAT))
    F = lambda **k: pd.DataFrame({"person_id__2026": [1, 2], "person_benunit_id__2026": [10, 20], "person_household_id__2026": [100, 200], "age__2026": [25, 25], "region__2026": ["SCOTLAND"] * 2, "household_weight__2026": [1.0, 1.0], **k})
    go("frame 26", lambda: Simulation(dataset=F(**{W + "__2026": [20000.0, 0.0]}))); go("frame 26,28", lambda: Simulation(dataset=F(**{W + "__2026": [20000.0, 0.0], W + "__2028": [8000.0, 0.0]})))
    go("frame 28 only", lambda: Simulation(dataset=F(**{W + "__2028": [8000.0, 0.0]}))); go("frame month", lambda: Simulation(dataset=F(**{W + "__2026-11": [20000.0, 0.0]})))
    go("frame 2034", lambda: Simulation(dataset=F(**{W + "__2034": [8000.0, 0.0]}))); go("subsample", lambda: Simulation(dataset=tables({W: [20000.0, 20000.0]}, 2026)).subsample(n=2, seed=1))
    def core(d):
        class D(Dataset):
            def __init__(self): pass
            def load_dataset(self):
                return {"person_id": {2026: np.array([1, 2])}, "person_benunit_id": {2026: np.array([10, 20])}, "person_household_id": {2026: np.array([100, 200])}, "benunit_id": {2026: np.array([10, 20])},
                        "household_id": {2026: np.array([100, 200])}, "household_weight": {2026: np.array([1.0, 1.0])}, "region": {2026: np.array(["SCOTLAND"] * 2)}, "age": {2026: np.array([25, 25])}, "council_tax": {2026: np.array([0.0, 0.0])}, "rent": {2026: np.array([0.0, 0.0])}, "tenure_type": {2026: np.array(["OWNED_OUTRIGHT"] * 2)}, **d}
        return lambda: Simulation(dataset=D())
    a = np.array
    go("core 26", core({W: {2026: a([20000.0, 0.0])}})); go("core 26,28", core({W: {2026: a([20000.0, 0.0]), 2028: a([8000.0, 0.0])}})); go("core 28 only", core({W: {2028: a([8000.0, 0.0])}}))
    go("core 28 rows swapped", core({"person_id": {2026: a([1, 2]), 2028: a([2, 1])}, W: {2028: a([0.0, 8000.0])}})); go("core month 28-05 rows swapped in 28", core({"person_id": {2026: a([1, 2]), 2028: a([2, 1])}, W: {"2028-05": a([0.0, 8000.0])}}))
    go("core 24, first 26", core({W: {2024: a([8000.0, 0.0])}})); go("core 2034", core({W: {2034: a([8000.0, 0.0])}})); go("core month 26-05", core({W: {"2026-05": a([8000.0, 0.0])}}))
    go("core babies 28 swapped, payment", core({"benunit_id": {2026: a([20, 10]), 2028: a([10, 20])}, "would_claim_uc": {2026: a([True, True])}, BABIES: {2028: a([2, 1])}, PREG: {2028: a([26, 0])}}), PAY)
    go("core babies 28 swapped, payment 2", core({"benunit_id": {2026: a([20, 10]), 2028: a([10, 20])}, "would_claim_uc": {2026: a([True, True])}, BABIES: {2028: a([2, 1])}, PREG: {2028: a([26, 0])}}), PAY, 1)
    go("core pay tax 27", core({"employment_income": {2026: a([30000.0, 30000.0])}, "employment_income_tax_paid": {2027: a([5000.0, 0.0])}}), "employment_income_tax_paid")
    fail("TABLE data, charge of person 1, 2023 to 2035, unless said", rows)


def test_2017():
    rows = []; get = ["lifetime_isa_bonus", C, "gov_tax", "gov_spending", "gov_balance"]
    for y in (2017, 2018, 2019):
        for paid, w in ((4000, 0), (4000, 1000), (4000, 4000), (1000, 1000)):
            s = Simulation(situation=one({"lifetime_isa_payments": {y: paid}, W: {y: w}})); z = Simulation(situation=one())
            rows.append(f"{y} pays {paid} takes out {w}: " + " ".join(f"{v[-9:]} {vals(s, v, [y])[0] - vals(z, v, [y])[0]:.2f}" for v in get))
    for y in (2016, 2017, 2018, 2020):
        for age, sav, lisa in ((25, 0, 8000), (25, 5000, 4000), (25, 13000, 4000), (25, 14000, 2500), (59, 9000, 4000), (60, 9000, 4000)):
            s = Simulation(situation=one({"age": {2015: age}, "lifetime_isa_balance": {y: lisa}}, savings={y: sav}))
            rows.append(f"{y} age {age} savings {sav} LISA {lisa}: " + " ".join(f"{n} {vals(s, v, [y])[0]}" for n, v in (("counts", "lifetime_isa_countable_capital"), ("UC", "universal_credit"), ("net", "household_net_income"))))
    fail("TABLE 2017", rows)


def test_balances_2017():
    """The 2017-18 rate also values Lifetime ISA balances in the means tests: compare 25% with this commit's rate."""
    rows = []; r = random.Random(17); s = {"people": {}, "benunits": {}, "households": {}}
    for h in range(400):
        mem = []
        for a in range(r.choice([1, 2])):
            p = f"p{h}_{a}"; mem.append(p); s["people"][p] = {"age": {2017: r.choice([18, 25, 39, 45, 59, 60])}, "employment_income": {2017: r.choice([0, 0, 5000, 12000])}, "lifetime_isa_balance": {2017: r.choice([0, 1000, 4000, 8000])}}
        s["benunits"][f"b{h}"] = {"members": mem, "would_claim_uc": {2017: True}}
        s["households"][f"h{h}"] = {"members": mem, "region": {2017: NATIONS[h % 5]}, "rent": {2017: 5000}, "tenure_type": {2017: "RENT_PRIVATELY"}, "council_tax": {2017: 1000}, "savings": {2017: r.choice([0, 4000, 9000, 14000, 15500])}}
    base = Simulation(situation=s); quarter = Simulation(situation=s, reform={"gov.hmrc.isa.lifetime.withdrawal_charge": {"2017": 0.25}})
    for v in ("universal_credit", "household_net_income"):
        x, z = (np.asarray(t.calculate(v, 2017), dtype=float) for t in (base, quarter)); d = x - z
        rows.append(f"{v}: sum here {x.sum():.2f}, at 25% {z.sum():.2f}; lower in {(d < -.02).sum()}, higher in {(d > .02).sum()} of {len(d)}; largest loss {d.min():.2f}; to nil {int(((x == 0) & (z > 0)).sum())}")
    fail("TABLE balances 2017", rows)


def test_claims():
    rows = []; Y = [2026, 2027, 2028]
    tr = {"self_employment_income": {2026: 4000}, "hours_worked": {2026: 1900}, "employment_status": {2026: "FT_SELF_EMPLOYED"}}
    for name, p, b in (("one withdrawal", {W: {2026: 20000}}, None), ("two", {W: {2026: 20000, 2027: 20000}}, None), ("pregnancy", {PREG: {2026: 26}}, None), ("twins", {PREG: {2026: 26}}, {BABIES: {2026: 2}}),
                       ("23 weeks", {PREG: {2026: 23}}, None), ("food 28", {FOOD: {2026: 28}}, None), ("trader pregnant", {**tr, CONF: {2026: True}}, None), ("trader not", tr, None), ("26 then 32 weeks", {PREG: {2026: 26, 2027: 32}}, None)):
        s = Simulation(situation=one(p, b)); rows.append(f"{name}: " + " ".join(f"{n} {vals(s, v, Y)}" for n, v in (("charge", C), ("payment", PAY), ("food", "best_start_foods"), ("UC", "universal_credit"), ("net", "household_net_income"))))
    fail("TABLE claims", rows)
