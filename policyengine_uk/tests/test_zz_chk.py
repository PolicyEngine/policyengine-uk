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


@pytest.mark.parametrize("year", range(2015, 2031))
def test_digest(year):
    P, B, HH, info = home_set(year)
    got = every(sim_of(P, B, HH, year), year); s = hashlib.sha256()
    for n in sorted(got): s.update(n.encode()); s.update(got[n][1].tobytes())
    t = got["tax_credits"][1]
    pytest.fail(f"DIG {year} {s.hexdigest()[:16]} n={len(got)} fam={len(info)} aw={(t > 0).sum()} sum={t.sum():.2f} pc={(got['pension_credit'][1] > 0).sum()} hb={(got['housing_benefit'][1] > 0).sum()}", pytrace=False)


KNOWN = set("tax_credits_applicable_income benefit_cap_welfare_benefits best_start_foods best_start_foods_qualifying_benefit best_start_grant best_start_qualifying_benefit child_tax_credit child_tax_credit_pre_minimum cliff_gap council_tax_reduction council_tax_reduction_applicable_income council_tax_reduction_working_age_applicable_income council_tax_reduction_working_age_unearned_income ctc_entitlement wtc_entitlement equiv_hbai_household_net_income equiv_hbai_household_net_income_ahc equiv_household_net_income gov_balance gov_spending hbai_benefits hbai_household_net_income hbai_household_net_income_ahc hbai_household_net_income_before_reset_to_zero household_benefits household_gross_income household_income_decile household_income_decile_ahc household_net_income household_net_income_ahc housing_benefit housing_benefit_applicable_income housing_benefit_benefit_cap housing_benefit_childcare_earnings_limit housing_benefit_entitlement housing_benefit_pre_benefit_cap housing_benefit_savings_credit_only_income in_absolute_poverty_fye2011_ahc in_absolute_poverty_fye2011_bhc in_poverty in_poverty_ahc in_poverty_bhc income_decile is_guarantee_credit_eligible is_housing_benefit_benefit_cap_exempt is_housing_benefit_benefit_cap_exempt_working_tax_credit is_on_cliff is_on_pawhp_relevant_benefit marginal_tax_rate marginal_tax_rate_wrt_employer_cost meets_tax_credit_criteria_for_targeted_childcare_entitlement meets_working_tax_credit_criteria_for_targeted_childcare_entitlement oxford_council_tax_reduction_universal_credit_income oxford_council_tax_reduction_universal_credit_other_income pension_credit_income poverty_gap poverty_gap_ahc poverty_gap_bhc pre_budget_change_household_benefits pre_budget_change_household_net_income pre_budget_change_ons_household_income_decile real_hbai_household_net_income real_hbai_household_net_income_ahc real_household_net_income real_household_net_income_ahc savings_credit_income squared_poverty_gap_ahc squared_poverty_gap_bhc tax_credit_award tax_credits tax_credits_reduction tax_free_childcare tax_free_childcare_program_eligible uc_benefit_cap_welfare_benefits working_tax_credit working_tax_credit_pre_minimum cost_of_living_means_tested_payment scottish_child_payment".split())


@pytest.mark.parametrize("years", [(2015, 2016), (2017, 2018), (2019, 2020), (2021, 2022), (2023,), (2024,), (2025, 2028)])
def test_entries(years):
    if not HAVE: pytest.skip("main")
    rows = []
    for year in years:
        P, B, HH, info = home_set(year, 78); base = sim_of(P, B, HH, year); b = every(base, year)
        cur = np.rint(b[CUR][1].astype(float) * 100).astype(int); r = np.random.default_rng(year)
        prev = np.where(r.random(len(cur)) < 0.6, cur + r.integers(-700000, 700000, len(cur)), r.integers(0, 4500000, len(cur)))
        prev = np.where(r.random(len(cur)) < 0.1, 0, np.maximum(prev, 0)); on = r.random(len(cur)) < 0.6; prev = np.where(on, prev, -100)
        L = np.array([law(int(c), int(p), year) for c, p in zip(cur, prev)])
        B2 = {k: ({**u, PREV: p / 100} if p >= 0 else u) for (k, u), p in zip(B.items(), prev)}
        s2 = sim_of(P, B2, HH, year); n = every(s2, year); rel = get(s2, REL, year)
        # the same homes with the lawful income put into the income test directly
        lifted = (b[APP][1] == 0) & (cur > 0)
        B3 = {k: {**u, APP: 0.0 if z else x / 100} for (k, u), x, z in zip(B.items(), L, lifted)}
        d = every(sim_of(P, B3, HH, year), year)
        apart = [k for k in n if k not in (APP, CUR) and not np.array_equal(n[k][1], d[k][1], equal_nan=n[k][1].dtype.kind == "f") and not (n[k][1].dtype.kind == "f" and np.allclose(n[k][1], d[k][1], atol=0.02, rtol=1e-5, equal_nan=True))]
        moved, stray, near = [], [], []
        hon = np.array([on[info == h].any() for h in range(H)])
        for k, (e, x) in b.items():
            y = n[k][1]
            df = (x != y) if x.dtype.kind != "f" else ~((x == y) | (np.isnan(x) & np.isnan(y)))
            if df.any():
                moved.append(k)
                if e == "benunit" and (df & ~on & hon[info]).any(): near.append(k)
                if e == "benunit" and df[~hon[info]].any() or e == "household" and df[~hon].any(): stray.append(k)
        t0, t1 = b["tax_credits"][1], n["tax_credits"][1]
        rows.append(f"ENT {year} fam {len(cur)} on {on.sum()} aw {(t0 > 0).sum()}/{(t1 > 0).sum()} rel off {np.abs(rel - L / 100).max():.4f} up {(t1 > t0).sum()} {(t1 - t0).max():.2f} dn {(t1 < t0).sum()} {(t0 - t1).max():.2f} otherfam {((t0 != t1) & ~on).sum()} stray {stray[:4]} samehome {near[:9]} apart {apart[:8]} NEW {sorted(set(moved) - KNOWN)}"[:395])
    pytest.fail("\n".join(rows), pytrace=False)


def fam(pay, ages, prev=None, year=2024, country="ENGLAND", second=None, extra=None, unit=None, home=None):
    P = {"a": {"age": 35, "child_tax_credit_reported": 1.0, "employment_income": pay, **(extra or {})}}; ms = ["a"]
    if second: P["s"] = {"age": 34, **second}; ms.append("s")
    for i, g in enumerate(ages): P[f"k{i}"] = {"age": g}; ms.append(f"k{i}")
    u = {"members": ms, "would_claim_CTC": True, "would_claim_WTC": True, "would_claim_uc": False, **(unit or {})}
    if prev is not None and HAVE: u[PREV] = prev
    return sim_of(P, {"b": u}, {"h": {"members": ms, "country": country, **(home or {})}}, year)


def test_named():
    W = {"hours_worked": 1560.0, "working_tax_credit_reported": 1.0}
    R = []
    def show(tag, sim, year, *names): R.append(f"NAM {tag}: " + " ".join(f"{n}={float(get(sim, n, year).sum()):.2f}" for n in names))
    c, t = "child_tax_credit", "tax_credits"
    show("ssp", fam(20000., [8], 20000., extra={"statutory_sick_pay": 1000.}), 2024, CUR, APP, c)
    show("20-24", fam(24000., [8], 20000., extra=W), 2024, t); show("24-20", fam(20000., [8], 24000., extra=W), 2024, t)
    show("pens lone prev30", fam(22000., [8], 30000., extra={"employee_pension_contributions": 2000.}), 2024, CUR, c)
    show("pens couple prev44", fam(18000., [8, 10], 44000., extra={"employee_pension_contributions": 900.}, second={"employment_income": 18000., "employee_pension_contributions": 900.}), 2024, CUR, c)
    show("pens lone none", fam(22000., [8], None, extra={"employee_pension_contributions": 2000.}), 2024, CUR, c)
    show("pens lone rise prev20", fam(22000., [8], 20000., extra={"employee_pension_contributions": 2000.}), 2024, CUR, c)
    show("under26 none 27200", fam(27200., [8]), 2024, c); show("under26 none 29700", fam(29700., [8]), 2024, c)
    show("2015 26min", fam(31000., [8], 26000., 2015), 2015, c); show("2015 none", fam(31000., [8], None, 2015), 2015, c)
    show("fall to under 26", fam(27200., [8], 29700.), 2024, c); show("fall more", fam(27200., [8], 40000.), 2024, c)
    show("rise from under 26", fam(29700., [8], 27200.), 2024, c)
    show("col", fam(27500., [8], 25000., 2023, extra={"statutory_sick_pay": 1500.}), 2023, CUR, c, "cost_of_living_means_tested_payment")
    show("2015 rise 5000", fam(23000., [8], 18000., 2015, extra=W), 2015, t); show("2016 rise 5000", fam(23000., [8], 18000., 2016, extra=W), 2016, t)
    show("two-year-old wtc", fam(18000., [2], 16190., extra=W), 2024, "targeted_childcare_entitlement", "meets_working_tax_credit_criteria_for_targeted_childcare_entitlement")
    show("two-year-old ctc", fam(16500., [2], 15000.), 2024, "targeted_childcare_entitlement")
    show("bsf 2021", fam(18000., [2], 16105., 2021, "SCOTLAND"), 2021, "best_start_foods"); show("bsf 2021 over", fam(18000., [2], 16200., 2021, "SCOTLAND"), 2021, "best_start_foods")
    show("mtr in band", fam(21000., [8], 20000.), 2024, "marginal_tax_rate"); show("mtr none", fam(21000., [8]), 2024, "marginal_tax_rate")
    show("nil", fam(2000., [8], 0., extra=W), 2024, t); show("2025", fam(21000., [8], 20000., 2025), 2025, t, "household_net_income")
    for y in (2008, 2011, 2012, 2013, 2014):
        try: show(f"{y}", fam(21000., [8], None, y, extra=W), y, t)
        except Exception as e: R.append(f"NAM {y}: {type(e).__name__} {str(e)[:120]}")
    pytest.fail("\n".join(R), pytrace=False)


def test_edges():
    if not HAVE: pytest.skip("main")
    R = []
    for year in (2015, 2016, 2020, 2024):
        r = np.random.default_rng(year); n = 400; up = 500000 if year == 2015 else 250000
        cur = r.integers(0, 6000000, n); step = r.choice([up - 1, up, up + 1, -250001, -250000, -249999, 0, 1, -1], n)
        prev = np.maximum(cur - step, 0); sick = np.minimum(r.integers(0, 90000, n) * (r.random(n) < 0.5), cur)
        P = {f"p{i}": {"age": 40, "employment_income": (cur[i] - sick[i]) / 100, "statutory_sick_pay": sick[i] / 100} for i in range(n)}
        B = {f"b{i}": {"members": [f"p{i}"], PREV: prev[i] / 100} for i in range(n)}
        HH = {f"h{i // 2}": {"members": [f"p{i}", f"p{i + 1}"]} for i in range(0, n, 2)}
        s = sim_of(P, B, HH, year); got = get(s, REL, year).astype(float); L = np.array([law(int(c), int(p), year) for c, p in zip(cur, prev)])
        off = np.abs(got - (L / 100).astype(np.float32)); w = int(off.argmax())
        R.append(f"EDG {year} differ {(off > 0).sum()} most {off.max():.4f} cur {cur[w]} prev {prev[w]} law {L[w]} got {got[w]:.4f}")
    from policyengine_uk.tests.test_year_specific_inputs_uprating import _observation
    d = _observation(2024, PREV, 20000.0); d.person["employment_income"] = 24000.0
    s = Simulation(dataset=d)
    R.append(f"EDG dataset {[float(get(s, REL, y)[0]) for y in (2024, 2025, 2026)]} cur {[float(get(s, CUR, y)[0]) for y in (2024, 2025, 2026)]}")
    try:
        P = {"a": {"age": 35, "child_tax_credit_reported": 1.0, "employment_income": 24000.}, "k": {"age": 8}}
        s = sim_of(P, {"b": {"members": ["a", "k"], PREV: 20000., "would_claim_CTC": True, "would_claim_uc": False}}, {"h": {"members": ["a", "k"]}}, 2024, reform={"gov.dwp.tax_credits.means_test.income_rise_disregard": {"2024-01-01.2026-12-31": 5000}})
        R.append(f"EDG reform rise 5000 rel {get(s, REL, 2024)[0]:.2f} ctc {get(s, 'child_tax_credit', 2024)[0]:.2f}")
    except Exception as e: R.append(f"EDG reform {type(e).__name__} {str(e)[:200]}")
    pytest.fail("\n".join(R), pytrace=False)
