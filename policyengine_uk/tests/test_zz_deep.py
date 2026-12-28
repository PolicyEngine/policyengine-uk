"""Throwaway: the deepest nesting of values asked for first, on more made-up homes and reforms."""
import sys, time, zlib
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
NAMES = """pension_credit_earnings_disregard income_decile in_poverty_ahc in_absolute_poverty_fye2011_ahc household_income_decile_ahc in_deep_poverty_ahc in_relative_poverty_ahc squared_poverty_gap_ahc in_deep_poverty household_income_decile in_deep_poverty_bhc in_relative_poverty_bhc in_absolute_poverty_fye2011_bhc in_poverty in_poverty_bhc squared_poverty_gap_bhc real_hbai_household_net_income_ahc poverty_gap_ahc equiv_hbai_household_net_income_ahc housing_benefit_entitlement poverty_gap_bhc equiv_hbai_household_net_income deep_poverty_gap poverty_gap real_hbai_household_net_income hbai_household_net_income_ahc gov_balance pawhp household_tax housing_benefit_non_dep_deductions gov_tax pre_budget_change_household_tax hbai_household_net_income pension_age_winter_heating_payment household_benefits_individual_non_dep_deduction hbai_household_net_income_before_reset_to_zero tv_licence pension_credit universal_credit housing_benefit income_tax extended_childcare_entitlement council_tax_reduction_relevant_universal_credit_payments disability_basic_income gift_aid_charge capital_gains_tax marginal_tax_rate uc_income_tax_on_trade winter_fuel_payment""".split()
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


def build(reform):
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
    return Simulation(situation=dict(people=P, benunits=B, households=H), reform=REFORMS[reform])


@pytest.mark.parametrize("shard", range(4))
def test_peak(shard, monkeypatch):
    jobs = [(r, n) for r in ['uc', 'cgt'] for n in NAMES][shard::4]
    here, f = 0, sys._getframe()
    while f: here += 1; f = f.f_back
    peak, original, frame = [0], Simulation.calculate, sys._getframe

    def spy(self, name, *a, **k):
        try:
            while True:
                frame(peak[0]); peak[0] += 1
        except ValueError: pass
        return original(self, name, *a, **k)

    sys.setrecursionlimit(5000)
    t0 = time.time(); fresh = {r: build(r) for r in ['uc', 'cgt']}
    monkeypatch.setattr(Simulation, "calculate", spy)
    out = []
    for r, name in jobs:
        if time.time() - t0 > 1000: break
        sim = fresh[r].clone(); peak[0] = 0
        try:
            v = np.asarray(sim.calculate(name, Y)); v = np.round(v.astype(float), 1) + 0.0 if v.dtype.kind in "fiub" else v
            code = f"{zlib.crc32(' '.join(map(str, v.tolist())).encode()) & 0xffff:04x}"
        except Exception as e: code = type(e).__name__
        out.append(f"{r}:{name}:{peak[0] - here}:{code}"); del sim
    pytest.fail(f"PEAK|{shard}|{len(out)}/{len(jobs)}|base {here}|{time.time() - t0:.0f}s\nQ|{shard}|" + " ".join(out), pytrace=False)
