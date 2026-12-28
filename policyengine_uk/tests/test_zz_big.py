"""Throwaway: the deepest nesting of values asked for first, on more made-up homes and reforms."""
import resource, sys, time, zlib
import numpy as np
import pytest
from policyengine_uk import Simulation

Y = 2025
SPAN = {f"{Y}-01-01.{Y + 1}-12-31": None}
R = lambda **k: {p.replace("__", "."): {f"{Y}-01-01.{Y}-12-31": v} for p, v in k.items()}
REFORMS = {
    "uc": {"gov.dwp.universal_credit.means_test.reduction_rate": {f"{Y}-01-01.{Y}-12-31": 0.7}},
    "cgt": {"gov.hmrc.cgt.basic_rate": {f"{Y}-01-01.{Y}-12-31": 0.3}, "gov.hmrc.cgt.higher_rate": {f"{Y}-01-01.{Y}-12-31": 0.45}},
    "pa": {"gov.hmrc.income_tax.allowances.personal_allowance.amount": {f"{Y}-01-01.{Y}-12-31": 9000}},
    "mix": {"gov.contrib.cec.state_pension_increase": 0.1, "gov.hmrc.income_tax.rates.uk[0].rate": {f"{Y}-01-01.{Y}-12-31": 0.22}, "gov.hmrc.cgt.basic_rate": {f"{Y}-01-01.{Y}-12-31": 0.22}},
    "lsr": {"gov.simulation.labour_supply_responses.substitution_elasticity": {f"{Y}-01-01.{Y}-12-31": 0.15}, "gov.simulation.labour_supply_responses.income_elasticity": {f"{Y}-01-01.{Y}-12-31": -0.05}, "gov.hmrc.income_tax.rates.uk[0].rate": {f"{Y}-01-01.{Y}-12-31": 0.22}},
    "none": None,
}
NAMES = """""".split()
W, T, G, RAS = "employment_income", "self_employment_income", "gift_aid", "personal_pension_contributions"
CG = "capital_gains_before_response"
RENT = lambda r, c: dict(property_income=r, property_rental_income=r, property_finance_costs=c)
HOMES = [
    ("LONDON", [([{"age": 60, "esa_income_reported": 5000, "pip_dl_category": "ENHANCED", G: 300}, {"age": 71, "state_pension_reported": 6000, G: 200}], True, False),
                ([{"age": 34, T: 9000, G: 2000, CG: 9000}, {"age": 33, W: 9000, G: 500, RAS: 400, **RENT(2400, 900)}, {"age": 0}, {"age": 6}], True, True)]),
    ("SCOTLAND", [([{"age": 41, T: 11000, G: 1500, RAS: 600, **RENT(3000, 1500)}, {"age": 40, "care_hours": 40, "carers_allowance_reported": 4000}, {"age": 9}], True, True),
                  ([{"age": 73, "state_pension_reported": 9000, T: 2500, G: 900}, {"age": 64, W: 6000, CG: 15000}], True, False),
                  ([{"age": 22, W: 8000, G: 100}], False, True)]),
    ("NORTHERN_IRELAND", [([{"age": 45, W: 52000, CG: 30000, G: 100}, {"age": 44, T: -2000, G: 1000}, {"age": 18, "current_education": "UPPER_SECONDARY"}], True, True),
                          ([{"age": 79, "state_pension_reported": 7000, "savings_interest_income": 3000, G: 4000}], False, False)]),
    ("WALES", [([{"age": 50, W: 13000, T: 1500, G: 6000, CG: 4000}, {"age": 49, G: 50, **RENT(1500, 700)}], True, True),
               ([{"age": 28, T: 12570, G: 1000}, {"age": 2}], False, True), ([{"age": 67, "state_pension_reported": 8000, W: 3000, G: 700}], False, False)]),
]


def build(reform, count):
    P, B, H, i = {}, {}, {}, 0
    keys = {k for _, us in HOMES for u, _, _ in us for d in u for k in d}
    blank = {k: 0 for k in keys} | {"pip_dl_category": "NONE", "current_education": "NOT_IN_EDUCATION"}
    for h, (region, units) in enumerate(HOMES):
        mem = []
        for n, (unit, married, uc) in enumerate(units):
            ids = []
            for d in unit:
                P[f"p{i}"] = {k: {Y: v} for k, v in (blank | d).items()}; ids.append(f"p{i}"); i += 1
            B[f"b{h}_{n}"] = dict(members=ids, is_married={Y: married}, would_claim_uc={Y: uc})
            mem += ids
        H[f"h{h}"] = dict(members=mem, region={Y: region}, rent={Y: 9000}, council_tax={Y: 1500}, tenure_type={Y: "RENT_PRIVATELY"})
    sit = dict(people=P, benunits=B, households=H)
    if count > 1: sit["axes"] = [[dict(name="savings_interest_income", period=Y, index=0, min=0, max=900, count=count)]]
    for p in P.values(): p[G] = {Y: 0}
    sit["axes"] = [[dict(name=G, period=Y, index=1, min=0, max=3000, count=count)]]
    return Simulation(situation=sit, reform=REFORMS[reform])


JOBS = [("none", 1500), ("pa", 600)]


@pytest.mark.parametrize("r,count", JOBS)
def test_big(r, count):
    sys.setrecursionlimit(5000)
    t0 = time.time(); sim = build(r, count); n = sim.populations["person"].count; t1 = time.time()
    try: v = np.asarray(sim.calculate("gov_balance", Y)); code = f"{v.sum():.0f}"
    except BaseException as e: code = type(e).__name__
    pytest.fail(f"BIG|{r}|{count}|people {n}|{code}|build {t1 - t0:.0f}s|run {time.time() - t1:.0f}s|peak {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024} MB", pytrace=False)
