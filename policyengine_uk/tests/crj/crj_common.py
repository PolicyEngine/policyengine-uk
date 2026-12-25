import contextlib, hashlib, importlib
from pathlib import Path
import numpy as np
from policyengine_uk import Simulation
import policyengine_uk
ON_FIX = (Path(policyengine_uk.__file__).parent / "utils/tariff_income.py").exists()
G = "policyengine_uk.variables.gov."
TARGETS = dict(
    utils_employee_ni=("policyengine_uk.utils.employee_ni", None, "primary_class_1_on_pay"),
    hb=(G + "dwp.housing_benefit.applicable_income.housing_benefit_tariff_income", "housing_benefit_tariff_income", "formula"),
    prim=(G + "hmrc.national_insurance.class_1.ni_class_1_employee_primary", "ni_class_1_employee_primary", "formula"),
    addl=(G + "hmrc.national_insurance.class_1.ni_class_1_employee_additional", "ni_class_1_employee_additional", "formula"),
    c4=(G + "hmrc.national_insurance.class_4.ni_class_4", "ni_class_4", "formula"),
    c4m=(G + "hmrc.national_insurance.class_4.ni_class_4_main", "ni_class_4_main", "formula"),
    c4x=(G + "hmrc.national_insurance.class_4.ni_class_4_maximum", "ni_class_4_maximum", "formula"),
    pcse=(G + "dwp.pension_credit.pension_credit_self_employment_deductions", "pension_credit_self_employment_deductions", "formula"),
    scse=(G + "local_authorities.council_tax_reduction.council_tax_reduction_scotland_self_employment_deductions", "council_tax_reduction_scotland_self_employment_deductions", "formula"),
)
def _gross(gift, basic_rate):
    return gift / (1 - basic_rate)
def _round(amount, increment):
    return np.ceil(amount / increment) * increment
def _steps(excess, step):
    return np.ceil(excess / step)

def sims(sim):
    out = [sim]
    b = getattr(sim, 'baseline', None)
    return out + ([b] if b is not None else [])

@contextlib.contextmanager
def mains_code(sim=None):
    """Run with main's code in place of the fixes'."""
    if not ON_FIX:
        yield
        return
    from policyengine_uk.tests.crj.crj_old import SOURCES
    swaps = []
    for k, (mod, cls, fn) in TARGETS.items():
        ns = {}
        exec(compile(SOURCES[k], "main:" + k, "exec"), ns)
        m = importlib.import_module(mod)
        old = getattr(ns[cls], fn) if cls else ns[fn]
        if not cls: swaps.append((getattr(m, fn), old.__code__))
        else:
            for q in sims(sim):
                for new in q.tax_benefit_system.variables[cls].formulas.values(): swaps.append((new, old.__code__))
    for mod, fn, old in (("policyengine_uk.utils.gift_aid", "grossed_up_gift", _gross), (G + "hmrc.income_tax.allowances.marriage_allowance_transferable_amount", "rounded_up", _round), ("policyengine_uk.utils.tariff_income", "tariff_steps", _steps)):
        swaps.append((getattr(importlib.import_module(mod), fn), old.__code__))
    for q in sims(sim):
        for new in q.tax_benefit_system.variables["marriage_allowance_transferable_amount"].formulas.values():
            if "rounded_up" in new.__globals__: swaps.append((new.__globals__["rounded_up"], _round.__code__))
    swaps = list({id(f): (f, c) for f, c in swaps}.values())
    kept = [f.__code__ for f, _ in swaps]
    for f, c in swaps: f.__code__ = c
    try: yield
    finally:
        for (f, _), c in zip(swaps, kept): f.__code__ = c

PLACES = [("SOUTH_EAST","MAIDSTONE"),("LONDON","MERTON"),("LONDON","NEWHAM"),("SOUTH_EAST","OXFORD"),("LONDON","WESTMINSTER"),("LONDON","KINGSTON_UPON_THAMES"),("WALES","CARDIFF"),("SCOTLAND","GLASGOW_CITY"),("NORTHERN_IRELAND","BELFAST")]
def situation(Y, n=225, gifts=True, seed=11):
    r = np.random.default_rng(seed); P, B, H = {}, {}, {}
    pick = lambda *a: float(np.round(r.choice(a), 2))
    def adult(name, old):
        d = {"age": int(r.choice([67, 72, 80, 90]) if old else r.choice([18, 24, 25, 40, 58, 64])),
             "employment_income": pick(0, 0, 0, 12_570, 50_270, 100_000, 125_140, 10_000, r.uniform(0, 60_000), r.uniform(5_000, 30_000), r.uniform(0, 200_000)),
             "self_employment_income": pick(0, 0, 0, 0, -3_000, 12_570, 50_270, r.uniform(0, 90_000), r.uniform(0, 20_000)),
             "savings_interest_income": pick(0, 0, 500, r.uniform(0, 6_000)),
             "dividend_income": pick(0, 0, 0, r.uniform(0, 20_000)),
             "property_income": pick(0, 0, 0, 0, r.uniform(0, 15_000)),
             "private_pension_income": pick(0, r.uniform(0, 30_000)) if old else 0.0,
             "state_pension_reported": pick(0, 6_000, 9_000) if old else 0.0,
             "personal_pension_contributions": pick(0, 0, 0, r.uniform(0, 6_000)),
             "pension_contributions_via_salary_sacrifice": pick(0, 0, 0, r.uniform(0, 5_000)),
             "capital_gains": pick(0, 0, 0, 0, r.uniform(0, 60_000)),
             "hours_worked": pick(0, 520, 1_040, 1_950),
             "is_full_year_category_a_director": bool(r.random() < .15),
             "would_claim_marriage_allowance": bool(r.random() < .9),
             "gift_aid": pick(0, 0, 0.01, 40, 800, r.uniform(0, 3_000))}
        if not gifts: d["gift_aid"] = 0.0
        P[name] = {k: {Y: v} for k, v in d.items()}
    for i in range(n):
        region, la = PLACES[i % 9]; home = []
        for f in range(2 if r.random() < .15 else 1):
            old = r.random() < .3; two = r.random() < .5; m = []
            for k in range(1 + two):
                m.append(f"p{i}_{f}_{k}"); adult(m[-1], old)
            if not old:
                for k in range(int(r.choice([0, 0, 1, 2]))):
                    m.append(f"c{i}_{f}_{k}"); P[m[-1]] = {"age": {Y: int(r.choice([0, 4, 11, 16]))}}
            B[f"b{i}_{f}"] = {"members": m, "is_married": {Y: bool(two and r.random() < .8)}, "would_claim_uc": {Y: bool(r.random() < .7)}, "would_claim_pc": {Y: bool(r.random() < .7)}, "claims_all_entitled_benefits": {Y: bool(r.random() < .5)}}
            home += m
        H[f"h{i}"] = {"members": home, "region": {Y: region}, "local_authority": {Y: la}, "council_tax": {Y: pick(0, 1_200, 2_000)}, "rent": {Y: pick(0, 6_000, 12_000)}, "tenure_type": {Y: "RENT_FROM_COUNCIL"},
                       "savings": {Y: pick(0, 0, 0, 5_999.99, 6_000, 6_000.01, 6_250, 10_000, 10_000.01, 10_500, 16_000, 16_000.01, r.uniform(0, 20_000), 60_000)}}
    return {"people": P, "benunits": B, "households": H}

def run(Y, reform, names, main=False, gifts=True, months=(), sit=None):
    ref = {p: {"2015-01-01.2030-12-31": v} for p, v in reform.items()} or None
    with np.errstate(all="ignore"), contextlib.ExitStack() as stack:
        s = Simulation(situation=situation(Y, gifts=gifts) if sit is None else sit, reform=ref)
        if main: stack.enter_context(mains_code(s))
        out = {v: np.asarray(s.calculate(v, Y)) for v in names}
        for v, m in months: out[v, m] = np.asarray(s.calculate(v, f"{Y}-{m:02d}"))
    out["_"] = s
    return out
def digest(out):
    h = hashlib.sha256()
    for k, v in out.items():
        if k != "_": h.update(np.where(np.isnan(v), np.nan, v.astype(np.float64)).tobytes())
    return h.hexdigest()[:10]
