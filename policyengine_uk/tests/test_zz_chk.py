"""Throwaway: a second set of made-up households."""
import hashlib
import warnings

import numpy as np
import pytest
from policyengine_uk import Simulation
from policyengine_uk.system import system

warnings.simplefilter("ignore")
PREV, REL, CUR, APP = "tax_credits_previous_year_income", "tax_credits_relevant_income", "tax_credits_current_year_income", "tax_credits_applicable_income"
HAVE = PREV in system.variables
NAT = ["NORTHERN_IRELAND", "WALES", "SCOTLAND", "ENGLAND"]
H = 44


def home_set(year, seed=77):
    r = np.random.default_rng([seed, year])
    P, B, HH, info = {}, {}, {}, []
    for h in range(H):
        allm = []
        for f in range(1 + int(r.random() < 0.4)):
            grown = f == 1 and r.random() < 0.4
            old = not grown and r.random() < 0.12
            couple = not grown and r.random() < 0.5
            kids = 0 if grown or old else int(r.choice([0, 1, 2, 3], p=[0.2, 0.35, 0.3, 0.15]))
            tc = not grown and r.random() < 0.85
            ms = []
            low = r.random() < 0.5
            for a in range(1 + couple):
                p = {"age": int(r.integers(66, 88) if old else r.integers(18, 24) if grown else r.integers(20, 60))}
                if old:
                    p["state_pension"] = float(r.integers(1500, 9500)); p["private_pension_income"] = float(r.choice([0, 0, 2500, 9000]))
                if not old or r.random() < 0.3:
                    if a == 0 or r.random() < 0.6:
                        p["employment_income"] = round(float(r.uniform(3000, 17000 if low else 38000)), 2)
                        p["hours_worked"] = float(r.choice([8, 16, 25, 30, 38])) * 52
                        if r.random() < 0.2: p["statutory_sick_pay"] = round(float(r.uniform(50, 3200)), 2)
                        if r.random() < 0.1: p["statutory_maternity_pay"] = round(float(r.uniform(300, 8000)), 2)
                        if r.random() < 0.1: p["statutory_paternity_pay"] = round(float(r.uniform(100, 400)), 2)
                        if r.random() < 0.2: p["employee_pension_contributions"] = round(float(r.uniform(100, 2500)), 2)
                    if r.random() < 0.2: p["self_employment_income"] = round(float(r.uniform(200, 18000)), 2)
                    if r.random() < 0.12: p["trading_loss"] = round(float(r.uniform(100, 12000)), 2)
                if r.random() < 0.3: p["savings_interest_income"] = round(float(r.uniform(10, 1800)), 2)
                if r.random() < 0.1: p["property_income"] = round(float(r.uniform(200, 5000)), 2)
                if r.random() < 0.08: p["pip_dl_category" if not old else "aa_category"] = "STANDARD" if not old else "LOWER"
                if r.random() < 0.06: p["carers_allowance_reported"] = 3000.0
                n = f"p{h}_{f}_{a}"; P[n] = p; ms.append(n)
            for c in range(kids):
                n = f"k{h}_{f}_{c}"; P[n] = {"age": int(r.integers(0, 18)), "childcare_expenses": float(r.choice([0, 0, 2000, 6000]))}; ms.append(n)
                if r.random() < 0.08: P[n]["dla_sc_category"] = "MIDDLE"
            u = {"members": ms}
            if tc:
                P[ms[0]]["child_tax_credit_reported"] = 1.0 if kids else 0.0
                P[ms[0]]["working_tax_credit_reported"] = float(r.random() < 0.85)
                P[ms[0]]["housing_benefit_reported"] = float(r.random() < 0.6)
                u.update(would_claim_CTC=True, would_claim_WTC=True, would_claim_uc=False, would_claim_pc=True)
                if r.random() < 0.1: P[ms[0]]["income_support_reported"] = 1.0; u["would_claim_IS"] = True
            B[f"b{h}_{f}"] = u; info.append(h); allm += ms
        HH[f"h{h}"] = {"members": allm, "country": NAT[h % 4], "rent": float(r.choice([0, 5200, 8320])), "tenure_type": str(r.choice(["RENT_FROM_COUNCIL", "RENT_PRIVATELY"])), "council_tax": 1400.0, "savings": float(r.choice([0, 0, 0, 9000]))}
    return P, B, HH, np.array(info)


def sim_of(P, B, HH, year, **kw):
    def dated(d): return {k: {i: v if i == "members" else {year: v} for i, v in x.items()} for k, x in d.items()}
    return Simulation(situation={"people": dated(P), "benunits": dated(B), "households": dated(HH)}, **kw)


def get(sim, name, year):
    x = sim.calculate(name, year); return np.asarray(getattr(x, "values", x))


def every(sim, year):
    out = {}
    for name in sorted(sim.tax_benefit_system.variables):
        v = sim.tax_benefit_system.variables[name]
        if name in (PREV, REL) or str(v.definition_period) != "year": continue
        try:
            x = get(sim, name, year); x = x.astype(str) if x.dtype == object else x
        except Exception as e:
            x = np.array([type(e).__name__])
        out[name] = (v.entity.key, x)
    return out


def law(cur, prev, year):
    band = 500000 if year == 2015 else 250000
    if prev < 0: return cur
    if cur > prev: return prev if cur - prev <= band else cur - band
    if prev > cur: return prev if prev - cur <= 250000 else cur + 250000
    return cur


KNOWN = set("tax_credits_applicable_income benefit_cap_welfare_benefits best_start_foods best_start_foods_qualifying_benefit best_start_grant best_start_qualifying_benefit child_tax_credit child_tax_credit_pre_minimum cliff_gap council_tax_reduction council_tax_reduction_applicable_income council_tax_reduction_working_age_applicable_income council_tax_reduction_working_age_unearned_income ctc_entitlement wtc_entitlement equiv_hbai_household_net_income equiv_hbai_household_net_income_ahc equiv_household_net_income gov_balance gov_spending hbai_benefits hbai_household_net_income hbai_household_net_income_ahc hbai_household_net_income_before_reset_to_zero household_benefits household_gross_income household_income_decile household_income_decile_ahc household_net_income household_net_income_ahc housing_benefit housing_benefit_applicable_income housing_benefit_benefit_cap housing_benefit_childcare_earnings_limit housing_benefit_entitlement housing_benefit_pre_benefit_cap housing_benefit_savings_credit_only_income in_absolute_poverty_fye2011_ahc in_absolute_poverty_fye2011_bhc in_poverty in_poverty_ahc in_poverty_bhc income_decile is_guarantee_credit_eligible is_housing_benefit_benefit_cap_exempt is_housing_benefit_benefit_cap_exempt_working_tax_credit is_on_cliff is_on_pawhp_relevant_benefit marginal_tax_rate marginal_tax_rate_wrt_employer_cost meets_tax_credit_criteria_for_targeted_childcare_entitlement meets_working_tax_credit_criteria_for_targeted_childcare_entitlement oxford_council_tax_reduction_universal_credit_income oxford_council_tax_reduction_universal_credit_other_income pension_credit_income poverty_gap poverty_gap_ahc poverty_gap_bhc pre_budget_change_household_benefits pre_budget_change_household_net_income pre_budget_change_ons_household_income_decile real_hbai_household_net_income real_hbai_household_net_income_ahc real_household_net_income real_household_net_income_ahc savings_credit_income squared_poverty_gap_ahc squared_poverty_gap_bhc tax_credit_award tax_credits tax_credits_reduction tax_free_childcare tax_free_childcare_program_eligible uc_benefit_cap_welfare_benefits working_tax_credit working_tax_credit_pre_minimum cost_of_living_means_tested_payment scottish_child_payment".split())


def fam(pay, ages, prev=None, year=2024, country="ENGLAND", second=None, extra=None, unit=None, home=None):
    P = {"a": {"age": 35, "child_tax_credit_reported": 1.0, "employment_income": pay, **(extra or {})}}; ms = ["a"]
    if second: P["s"] = {"age": 34, **second}; ms.append("s")
    for i, g in enumerate(ages): P[f"k{i}"] = {"age": g}; ms.append(f"k{i}")
    u = {"members": ms, "would_claim_CTC": True, "would_claim_WTC": True, "would_claim_uc": False, **(unit or {})}
    if prev is not None and HAVE: u[PREV] = prev
    return sim_of(P, {"b": u}, {"h": {"members": ms, "country": country, **(home or {})}}, year)



@pytest.mark.parametrize("year", range(2015, 2025))
def test_moves(year):
    skip = ("marginal", "cliff", "is_on_cliff")
    rows = []
    for seed in (91, 92):
        P, B, HH, info = home_set(year, seed)
        r = np.random.default_rng([year, seed]); ks = list(B)
        def every2(sim):
            out = {}
            for name in sorted(sim.tax_benefit_system.variables):
                v = sim.tax_benefit_system.variables[name]
                if name in (PREV, REL) or str(v.definition_period) != "year" or any(q in name for q in skip): continue
                try: x = get(sim, name, year)
                except Exception: continue
                out[name] = (v.entity.key, x)
            return out
        b = every2(sim_of(P, B, HH, year)); cur = b[CUR][1].astype(float)
        prev = np.maximum(0, np.round(cur + r.uniform(-9000, 9000, len(cur)), 2)); on = r.random(len(cur)) < 0.8
        B2 = {n: ({**B[n], PREV: float(prev[i])} if on[i] else B[n]) for i, n in enumerate(ks)}
        n = every2(sim_of(P, B2, HH, year))
        for nm, (e, x) in b.items():
            if nm in KNOWN or "decile" in nm: continue
            y = n[nm][1]
            if x.dtype.kind in "OUS":
                if (x.astype(str) != y.astype(str)).any(): rows.append(f"{nm} text")
                continue
            d = np.nan_to_num(y.astype(float)) - np.nan_to_num(x.astype(float))
            if (d != 0).any(): rows.append(f"{nm} +{(d > 0).sum()}/{d.max():.2f} -{(d < 0).sum()}/{-d.min():.2f}")
    out = [f"MOV {year} " + "; ".join(rows[q:q + 6]) for q in range(0, len(rows), 6)]
    pytest.fail("\n".join(out) or f"MOV {year} none", pytrace=False)


def test_winter():
    R = []
    for c in ("ENGLAND", "SCOTLAND"):
        for tag, inc, prev in (("rise none", 30500., None), ("rise", 30500., 28000.), ("fall none", 28000., None), ("fall", 28000., 31000.)):
            s = fam(0., [8], prev, 2024, c, extra={"age": 70, "state_pension": 10000., "private_pension_income": inc - 9700.}, unit={"would_claim_pc": True})
            R.append(f"WIN {c} {tag} " + " ".join(f"{q}={float(get(s, q, 2024).sum()):.2f}" for q in (CUR, "tax_credits", "winter_fuel_payment", "pension_age_winter_heating_payment", "pension_credit", "household_net_income")))
    for tag, prev in (("none", None), ("16000", 16000.), ("20000", 20000.)):
        for pay in (18000., 16000.):
            s = fam(pay, [2], prev, 2024, extra={"hours_worked": 1560., "working_tax_credit_reported": 1.})
            R.append(f"WIN two {pay} prev {tag} " + " ".join(f"{q}={float(get(s, q, 2024).sum()):.2f}" for q in ("tax_credits", "targeted_childcare_entitlement", "household_net_income")))
    pytest.fail("\n".join(R), pytrace=False)
