"""Throwaway reader's tables: which inputs carry, by every way in. Made-up households only."""
import hashlib, random, warnings
import numpy as np, pandas as pd, pytest
from policyengine_core.data import Dataset
from policyengine_core.enums import Enum
from policyengine_uk import Simulation
from policyengine_uk.data import UKMultiYearDataset, UKSingleYearDataset
from policyengine_uk.system import system
from policyengine_uk.scenarios.no_economic_assumptions import *
from policyengine_uk.scenarios import no_economic_assumptions as FLAT
FLAT = getattr(FLAT, "no_economic_assumptions", FLAT)

warnings.filterwarnings("ignore")
SIX = ["best_start_expected_babies", "best_start_foods_pregnancy_paid_weeks", "best_start_pregnancy_weeks", "lifetime_isa_withdrawals",
       "lifetime_isa_withdrawals_towards_first_home", "uc_is_in_pregnancy_or_post_confinement_period"]
NINE = ["childcare_grant_assessed_dependants_income", "employment_income_tax_paid", "uc_migration_claim", "uc_migration_first_assessment_start",
        "uc_migration_income_deduction", "uc_migration_indicative_amount", "uc_migration_maximum_amount", "uc_migration_total_legacy_amount", "unused_pension_annual_allowance"]
SKIP = {"person_id", "benunit_id", "household_id", "person_benunit_id", "person_household_id", "household_weight"}
PLAIN = sorted(n for n, v in system.variables.items() if v.is_input_variable() and n not in SKIP | {"carers_allowance_care_charges"}) + NINE
SIZE = {"person": 3, "benunit": 2, "household": 2}
W, C = "lifetime_isa_withdrawals", "lifetime_isa_withdrawal_charge"
READ = (2025, 2026, 2027, 2028, 2030, 2032, 2034)


def dig(x, n=3):
    return hashlib.sha1(repr(x).encode()).hexdigest()[:n]


def fail(title, rows):
    out = []
    for r in rows:
        while len(r) > 380: out.append(r[:380]); r = "  " + r[380:]
        out.append(r)
    pytest.fail("\n".join([title] + out), pytrace=False)


def value(name):
    v = system.variables[name]; n = SIZE[v.entity.key]
    if v.value_type is Enum:
        names = [e.name for e in v.possible_values]
        other = [x for x in names if x != v.default_value.name][0]
        return np.array([other] + [v.default_value.name] * (n - 1))
    if v.value_type is bool: return np.array([not v.default_value] + [v.default_value] * (n - 1))
    if v.value_type in (int, float): return np.array([v.default_value + 3] + [v.default_value] * (n - 1), dtype=v.value_type)
    raise TypeError(v.value_type)


def tables(year, names):
    t = {"person": {"person_id": [1, 2, 3], "person_benunit_id": [10, 10, 20], "person_household_id": [100, 100, 200], "age": [30, 31, 40]},
         "benunit": {"benunit_id": [10, 20]},
         "household": {"household_id": [100, 200], "household_weight": [1.0, 1.0], "region": ["SCOTLAND", "WALES"],
                       "tenure_type": ["OWNED_OUTRIGHT"] * 2, "rent": [0.0, 0.0], "council_tax": [0.0, 0.0]}}
    for n in names: t[system.variables[n].entity.key][n] = value(n)
    return t


def single(names, year=2026):
    t = tables(year, names)
    return UKSingleYearDataset(**{k: pd.DataFrame(v) for k, v in t.items()}, fiscal_year=year)


def frame(names, year=2026):
    t = tables(year, names); f = {}
    own = {"person": [0, 1, 2], "benunit": [0, 0, 1], "household": [0, 0, 1]}
    for k, cols in t.items():
        for c, v in cols.items(): f[f"{c}__{year}"] = np.asarray(v)[own[k]]
    return pd.DataFrame(f)


def core(names, year=2026):
    t = tables(year, names); d = {c: {year: np.asarray(v)} for cols in t.values() for c, v in cols.items()}
    class D(Dataset):
        def __init__(self): pass
        def load_dataset(self): return d
    return D()


def blank():
    return {"people": {p: {"age": {2015: a}} for p, a in (("a", 30), ("b", 31), ("c", 40))}, "benunits": {"x": {"members": ["a", "b"]}, "y": {"members": ["c"]}},
            "households": {"h": {"members": ["a", "b"], "region": {2015: "SCOTLAND"}}, "i": {"members": ["c"], "region": {2015: "WALES"}}}}


def by_set(names, year=2026):
    s = Simulation(situation=blank())
    for n in names: s.set_input(n, year, value(n))
    return s


ROUTES = {"set2026": by_set, "set2018": lambda n: by_set(n, 2018), "single2026": lambda n: Simulation(dataset=single(n)),
          "single2023": lambda n: Simulation(dataset=single(n, 2023)), "frame2026": lambda n: Simulation(dataset=frame(n)), "core2026": lambda n: Simulation(dataset=core(n)),
          "flat2026": lambda n: Simulation(dataset=single(n), scenario=FLAT)}


@pytest.mark.parametrize("route", list(ROUTES))
def test_carry(route):
    got = {}
    def read(sim, n, y):
        try:
            x = sim.calculate(n, y)
            x = x.decode_to_str() if hasattr(x, "decode_to_str") else np.asarray(x)
            return [str(i) if x.dtype.kind in "OUS" else round(float(i), 3) for i in x]
        except Exception as e: return type(e).__name__
    def do(names):
        try: sim = ROUTES[route](names)
        except Exception as e:
            if len(names) == 1: got[names[0]] = "X" + type(e).__name__; return
            do(names[: len(names) // 2]); do(names[len(names) // 2 :]); return
        for n in names: got[n] = [read(sim, n, y) for y in READ]
    for i in range(0, len(PLAIN), 60): do(PLAIN[i : i + 60])
    rest = [n for n in PLAIN if n not in SIX]
    bad = [n for n in PLAIN if isinstance(got[n], str)]
    six = "; ".join(f"{n[-14:]} " + ",".join(str(r[0]) if isinstance(r, list) else r for r in got[n]) if isinstance(got[n], list) else f"{n[-14:]} {got[n]}" for n in SIX)
    fail(f"TABLE carry {route} read {READ}", [f"others {len(rest)} digest {dig([got[n] for n in rest], 12)} refused {len(bad)} {bad[:4]}", "six " + six, "".join(dig(got[n], 2) for n in rest)])
