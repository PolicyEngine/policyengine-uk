"""Throwaway table, not for merging: cases of the second readings on made-up homes."""
import pytest
from policyengine_uk import Simulation

def sim(y, people, bus, hh, **kw):
    w = lambda d: {k: ({y: v} if not isinstance(v, (list, dict)) else v) for k, v in d.items()}
    return Simulation(situation={"people": {k: w(v) for k, v in people.items()}, "benunits": {k: w(v) for k, v in bus.items()}, "households": {k: w(v) for k, v in hh.items()}}, **kw)

def get(s, y, *names):
    o = []
    for n in names:
        try: o.append(f"{n}={float(s.calculate(n, y).sum()):.2f}")
        except Exception as e: o.append(f"{n}={type(e).__name__}:{str(e)[:80]}")
    return " ".join(o)

def test_table():
    L = []; add = lambda t, s, y, *n: L.append(f"{t}: " + get(s, y, *n))
    for son in (True, False):
        for cap in ("benunit", "household only"):
            y = 2026; p = {"a": dict(age=80, private_pension_income=9000), "b": dict(age=71, private_pension_income=9000)}
            b = {"c": dict(members=["a", "b"], would_claim_pc=True, would_claim_housing_benefit=True)}
            if cap == "benunit": b["c"]["benunit_reported_capital"] = 20000
            if son:
                p["s"] = dict(age=40, employment_income=30000); b["s"] = dict(members=["s"], would_claim_uc=False, would_claim_housing_benefit=False)
                if cap == "benunit": b["s"]["benunit_reported_capital"] = 0
            for conf in (None, True):
                bb = {k: dict(v) for k, v in b.items()}
                if conf: bb["c"]["has_continuous_savings_credit_award_since_before_april_2016"] = True
                s = sim(y, p, bb, {"h": dict(members=list(p), country="ENGLAND", tenure_type="RENT_FROM_COUNCIL", rent=7200, savings=20000)})
                add(f"3472 son={son} {cap} confirmed={conf}", s, y, "savings_credit", "housing_benefit", "housing_benefit_assessable_capital", "household_net_income")
    for dla in ("dla", "dla+flag", "pip? none"):
        for y, age, born in ((2026, 11, 20150505), (2026, 13, 20130505), (2017, 11, 20060505)):
            c = dict(age=age, date_of_birth=born, childcare_expenses=3650, is_parent=False, is_claimant_or_partner=False)
            if dla.startswith("dla"): c["dla_sc_category"] = "MIDDLE"
            if dla == "dla+flag": c["is_disabled_for_benefits"] = True
            s = sim(y, {"p": dict(age=39, employment_income=54000, is_parent=True, is_claimant_or_partner=True), "c": c}, {"b": dict(members=["p", "c"], would_claim_uc=False, would_claim_CTC=False, would_claim_WTC=False)}, {"h": dict(members=["p", "c"], region="LONDON", tenure_type="OWNED_OUTRIGHT", rent=0)})
            add(f"3405 {y} age {age} {dla}", s, y, "tax_free_childcare", "dla", "is_disabled_for_benefits")
    for per in (None, 1, 2):
        b = dict(members=["p", "c"], would_claim_uc=False)
        if per: b["tax_free_childcare_eligible_declaration_periods"] = per
        s = sim(2026, {"p": dict(age=39, employment_income=54000), "c": dict(age=11, date_of_birth=20150505, childcare_expenses=2000)}, {"b": b}, {"h": dict(members=["p", "c"], region="LONDON")})
        add(f"3405 declaration periods {per}", s, 2026, "tax_free_childcare")
    for y, born, age in ((2024, 20211101, 2), (2025, 20221101, 2), (2026, 20231101, 2), (2026, 20230901, 3), (2026, 20230501, 3)):
        for t in (None, 0):
            c = dict(age=age, date_of_birth=born)
            if t is not None: c["targeted_childcare_entitlement"] = t
            s = sim(y, {"p": dict(age=35, employment_income=40000, is_parent=True), "c": c}, {"b": dict(members=["p", "c"])}, {"h": dict(members=["p", "c"], region="LONDON")})
            add(f"3404 {y} born {born} targeted entered={t}", s, y, "extended_childcare_entitlement_total_per_child", "universal_childcare_entitlement", "extended_childcare_entitlement", "household_net_income")
    base = {"a": dict(age=30, self_employment_income=1200, is_parent=True), "b": dict(age=30, self_employment_income=0, is_parent=True), "k": dict(age=0, is_parent=False, is_claimant_or_partner=False)}
    for y in (2019, 2020, 2021, 2022, 2026):
        s = sim(y, base, {"u": dict(members=["a", "b", "k"])}, {"h": dict(members=["a", "b", "k"], region="NORTH_WEST", tenure_type="OWNED_OUTRIGHT")})
        add(f"3381 {y}", s, y, "universal_credit", "uc_earned_income", "uc_mif_applies", "household_net_income")
    def mat(wk23, wk24, other):
        p = {"a": dict(age=35, employment_income={2024: 15000, 2023: 15000}), "b": dict(age=32, statutory_maternity_pay={2023: 180, 2024: 6840}), "k": dict(age=2), "j": dict(age=0)}
        if wk23: p["b"]["statutory_maternity_pay_weeks"] = {2023: 1}
        if wk24: p["b"].setdefault("statutory_maternity_pay_weeks", {})[2024] = 38
        b = {"u": dict(members=["a", "b", "k", "j"], would_claim_uc=False)}; h = {"h": dict(members=["a", "b", "k", "j"], region="LONDON")}
        if other: p["z"] = dict(age=30, statutory_maternity_pay={2024: 5000}, statutory_maternity_pay_weeks={2024: 38}); b["z"] = dict(members=["z"]); h["z"] = dict(members=["z"], region="LONDON")
        s = sim(2024, p, b, h)
        for n in ("tax_credits_current_year_income", "tax_credits_applicable_income"):
            try: return f"{n}={s.calculate(n, 2024)[:1]}"
            except Exception as e: r = f"{type(e).__name__}:{str(e)[:90]}"
        return r
    for a in ((0, 0, 0), (1, 0, 0), (1, 0, 1), (1, 1, 0), (0, 1, 0)): L.append(f"3427 weeks23={a[0]} weeks24={a[1]} other family={a[2]}: {mat(*a)}")
    pytest.fail("\n" + "\n".join(L))
