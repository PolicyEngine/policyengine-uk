"""Throwaway: compares one commit with another on made-up homes. Not for merging."""
import hashlib, math, random
from fractions import Fraction
import numpy as np, pandas as pd, pytest
from policyengine_uk import Simulation, Microsimulation
from policyengine_uk.data import UKSingleYearDataset

HPI = "gov.economic_assumptions.indices.obr.house_prices"
CPI = "gov.economic_assumptions.indices.obr.lagged_cpi"
BANDS = [(2_000_000, 2500), (2_500_000, 3500), (3_500_000, 5000), (5_000_000, 7500)]
S = "high_value_council_tax_surcharge"
DEF = "gov.hmrc.council_tax.high_value_surcharge.deferral"
REGIONS = ["LONDON", "SOUTH_EAST", "NORTH_EAST", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]
ENG = {"LONDON", "SOUTH_EAST", "NORTH_EAST"}
TEN = ["OWNED_OUTRIGHT", "OWNED_WITH_MORTGAGE", "RENT_PRIVATELY", "RENT_FROM_COUNCIL"]
BASE = Simulation(situation={"people": {"a": {}}}).tax_benefit_system
HAS = S + "_deferred" in BASE.variables
ADD = "additional_home_value" in BASE.variables


def lv(path, y, sys=BASE):
    return Fraction(str(sys.parameters.get_child(path)(f"{y}-01-01")))


def charge(value, entered, year, sys=BASE):
    """The law's charge: band of the value in 2026 prices, amount from the published table and CPI."""
    if year < 2028 or value <= 0:
        return 0.0
    v26 = Fraction(str(value)) * lv(HPI, 2026, sys) / lv(HPI, entered, sys)
    a = 0
    for t, c in BANDS:
        if v26 >= t:
            a = c
    return float(a * lv(CPI, year) / lv(CPI, 2028))


def pennies(entered, sys=BASE):
    out = []
    for t, _ in BANDS:
        p = math.ceil(Fraction(t) * lv(HPI, entered, sys) / lv(HPI, 2026, sys) * 100)
        out += [(p - 1) / 100, p / 100, (p + 1) / 100]
    return out


def h(*arrays):
    return hashlib.sha256(b"".join(np.round(np.asarray(a, dtype=float), 2).tobytes() for a in arrays)).hexdigest()[:10]


def draw(year, n, seed):
    r = random.Random(seed * 10000 + year)
    lim = pennies(year)
    ppl, bu, hh, info = {}, {}, {}, []
    for i in range(n):
        kind = r.choice(["one", "couple", "couple_kids", "two_families", "pensioners"])
        ages = {"one": [r.randint(20, 90)], "couple": [r.randint(25, 60)] * 2, "couple_kids": [35, 37, r.randint(0, 15), 5],
                "two_families": [55, 57, 28, 3], "pensioners": [70, r.randint(68, 95)]}[kind]
        names = []
        for j, a in enumerate(ages):
            p = {"age": {year: a}}
            if a >= 18:
                p["employment_income"] = {year: r.choice([0, 0, 12570, 20000, 50270, r.randint(1, 90000), 150000])}
                p["private_pension_income"] = {year: r.choice([0, 0, r.randint(1, 30000)])}
                p["savings_interest_income"] = {year: r.choice([0, 500, r.randint(0, 3000)])}
                if r.random() < 0.1:
                    p["self_employment_income"] = {year: r.choice([-5000, 8000])}
            ppl[f"p{i}_{j}"] = p
            names.append(f"p{i}_{j}")
        if kind == "two_families":
            bu[f"b{i}a"] = {"members": names[:2]}
            bu[f"b{i}b"] = {"members": names[2:]}
        else:
            bu[f"b{i}"] = {"members": names}
        v = r.choice([0, -1, 250000, r.choice(lim), r.choice(lim), r.choice(lim), r.randint(1_500_000, 9_000_000), 1e8])
        reg, ten = r.choice(REGIONS + ["LONDON"] * 4), r.choice(TEN + ["OWNED_OUTRIGHT"] * 3)
        sav = r.choice([0, -10, 16000, 16001, 100000])
        hh[f"h{i}"] = {"members": names, "region": {year: reg}, "tenure_type": {year: ten}, "main_residence_value": {year: v},
                       "savings": {year: sav}, "council_tax": {year: r.choice([0, 1500, 3000])}}
        info.append((kind, reg, ten, v))
    return {"people": ppl, "benunits": bu, "households": hh}, info


def one(year=2028, adults=1, person=None, home=None, second=None, reform=None):
    people = {"a": {"age": {year: 60}, **{k: {year: v} for k, v in (person or {}).items()}}}
    if second is not None:
        people["b"] = {"age": {year: 60}, **{k: {year: v} for k, v in second.items()}}
    H = {"region": "LONDON", "tenure_type": "OWNED_OUTRIGHT", "main_residence_value": 2_300_000, "council_tax": 0, **(home or {})}
    return Simulation(situation={"people": people, "benunits": {"u": {"members": list(people)}},
                                 "households": {"h": {"members": list(people), **{k: {year: v} for k, v in H.items()}}}}, reform=reform)


def test_d_disability():
    if not HAS:
        pytest.fail("DD no deferral here")
    rich = {"employment_income": 96000}
    band, cat, D = "has_council_tax_disabled_band_reduction", "council_tax_liability_disregard_category", S + "_deferred"
    pip = {**rich, "pip_dl": 8500}
    cases = {
        "nothing": (rich, {}), "enhanced PIP, no decision": (pip, {}), "PIP standard 3,800": ({**rich, "pip_dl": 3800}, {}),
        "PIP, band no": (pip, {band: False}), "PIP, category not disregarded": ({**pip, cat: "NOT_DISREGARDED"}, {}),
        "PIP, both no": ({**pip, cat: "NOT_DISREGARDED"}, {band: False}), "impaired, band no": ({**rich, cat: "SEVERELY_MENTALLY_IMPAIRED"}, {band: False}),
        "band yes": (rich, {band: True}), "PIP, student category": ({**pip, cat: "STUDENTS_ETC"}, {}),
    }
    out = []
    for k, (p, hm) in cases.items():
        out.append(f"DD {k}: deferred {float(one(person=p, home={'savings': 60000, **hm}).calculate(D, 2028)[0]):.0f}")
    y = 2028
    for other in (None, True, False):
        homes = {"mine": {"members": ["a"]}, "other": {"members": ["b"]}}
        for x in homes.values():
            x.update({k: {y: v} for k, v in dict(region="LONDON", tenure_type="OWNED_OUTRIGHT", main_residence_value=2_300_000, savings=60000).items()})
        if other is not None:
            homes["other"][band] = {y: other}
        sim = Simulation(situation={"people": {"a": {"age": {y: 60}, "employment_income": {y: 96000}, "pip_dl": {y: 8500}}, "b": {"age": {y: 60}, "employment_income": {y: 96000}}},
                                    "benunits": {"u": {"members": ["a"]}, "w": {"members": ["b"]}}, "households": homes})
        out.append(f"DD two homes in one run, PIP in mine, other home's band entered {other}: deferred mine/other {sim.calculate(D, y).tolist()}")
    pytest.fail("\n".join(out))



def test_g_stated_examples():
    D, out = S + "_deferred", []
    on = {f"{DEF}.deduct_from_tax": {"2028": True}}
    e = {"employment_income": 96000.01}
    for t, c, s in ((9900.00, 9899.99, 6100.01), (10000.03, 10000.02, 5999.98)):
        out.append(f"trusts {t}: {float(one(person=e, home=dict(unit_and_investment_trusts=t, corporate_wealth=c, savings=s)).calculate(D, 2028)[0]):.0f}")
    obr = {f"{DEF}.{k}": {"2028": v} for k, v in {"income.limit": 29999.99, "income.sources": ["hbai_household_net_income"], "require_both_tests": True, "capital.limit": 1e12, "disability_route": False, "take_up": 0.75, "deduct_from_tax": True}.items()}
    p = dict(employment_income=80000.16, private_pension_income=10000.01, employee_pension_contributions=40000.17, income_tax=15000, national_insurance=5000)
    sim = one(person=p, home=dict(savings=100000), reform=obr)
    out.append(f"OBR 30,000: hbai {float(sim.calculate('hbai_household_net_income', 2028)[0]):.6f} deferred {float(sim.calculate(D, 2028)[0]):.0f}")
    r = dict(private_pension_income=28000, savings_interest_income=2000, age=68)
    for name, ref in (("off", None), ("on", on)):
        sim = one(person=r, home=dict(savings=60000), reform=ref)
        out.append(f"retired {name}: " + "/".join(f"{float(sim.calculate(v, 2028)[0]):.0f}" for v in (S + "_liability", D, S)))
    if ADD:
        ix = {HPI: {"2026-01-01.2026-12-31": 1.10000049, "2028-01-01.2028-12-31": 1.12132703}}
        for v in (2038775.51, 2038775.52):
            out.append(f"changed index {v}: {float(one(home=dict(main_residence_value=v), reform=ix).calculate(S, 2028)[0]):.0f}")
        out.append(f"negative and huge additional: {[float(one(home=dict(main_residence_value=0, additional_home_value=v, additional_home_country='ENGLAND')).calculate(S, 2028)[0]) for v in (-5e6, 0, 1e12)]}")
    pytest.fail("GG " + " | ".join(out))
