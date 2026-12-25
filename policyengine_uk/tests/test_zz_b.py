import numpy as np
from policyengine_uk import Simulation

S = dict(age=40, is_parent=True, current_education="TERTIARY")
LAST = {}


def sim(children, year, country, **kw):
    people, bus, hhs = {}, {}, {}
    for i, c in enumerate(children):
        people[f"s{i}"] = {k: {year: v} for k, v in S.items()}
        people[f"c{i}"] = {k: {year: v} for k, v in {"age": 17, "current_education": "UPPER_SECONDARY", **c}.items()}
        bus[f"b{i}"] = dict(members=[f"s{i}", f"c{i}"])
        hhs[f"h{i}"] = dict(members=[f"s{i}", f"c{i}"], country={year: country if isinstance(country, str) else country[i % len(country)]})
    return Simulation(situation=dict(people=people, benunits=bus, households=hhs), **kw)


def net(children, year, country, **kw):
    return np.asarray(sim(children, year, country, **kw).calculate("student_support_child_net_income", year))[1::2].astype(float)


COUNTED = {"employment_income": 30000, "self_employment_income": 30000, "savings_interest_income": 9000, "dividend_income": 15000, "property_income": 15000, "private_pension_income": 8000, "miscellaneous_income": 4000, "tax_free_savings_income": 3000, "lump_sum_income": 3000, "sublet_income": 9000, "statutory_maternity_pay": 5000, "other_investment_income": 3000, "private_transfer_income": 2000, "maintenance_income": 2000, "spousal_maintenance_income": 1000, "individual_savings_account_dividend_income": 1000}
OUT = {"esa_contrib_reported": 6000, "incapacity_benefit_reported": 5000, "statutory_sick_pay": 5000}


def draw(rng, big=False):
    c = {k: round(float(rng.uniform(0, m * (4 if big else 1))), 2) for k, m in COUNTED.items() if rng.random() < 0.3}
    c.setdefault("employment_income", round(float(rng.uniform(5000, 25000)), 2))
    d = {k: round(float(rng.uniform(0, m)), 2) for k, m in OUT.items() if rng.random() < 0.6}
    return c, d


def full(items, key):
    return items


REFORM = {"gov.hmrc.income_tax.rates.uk[0].rate": {"2020-01-01.2035-12-31": 0.33}, "gov.hmrc.income_tax.allowances.personal_allowance.amount": {"2020-01-01.2035-12-31": 0}, "gov.hmrc.national_insurance.class_1.employee_scale[1].rate": {"2020-01-01.2035-12-31": 0.2}}


def compare(year, country, big=False, reform=None, n=60):
    rng = np.random.default_rng(year + 7 * big)
    drawn = [draw(rng, big) for _ in range(n)]
    kw = dict(reform=reform) if reform else {}
    plain = net([c for c, d in drawn], year, country, **kw)
    also = net([{**c, **d, "maintenance_expenses": 500, "ni_class_3": 300} for c, d in drawn], year, country, **kw)
    # hand sum without disregarded income
    s0 = sim([c for c, d in drawn], year, country, **kw)
    s1 = sim([{**c, **d} for c, d in drawn], year, country, **kw)
    t0, t1 = [np.asarray(s.calculate("income_tax", year))[1::2].astype(float) for s in (s0, s1)]
    c0, c1 = [np.asarray(s.calculate("income_tax_charges", year))[1::2].astype(float) for s in (s0, s1)]
    t0, t1 = t0 - c0, t1 - c1
    n0, n1 = [np.asarray(s.calculate("national_insurance", year))[1::2].astype(float) for s in (s0, s1)]
    gross = np.array([sum(v for k, v in c.items() if k != "employment_income") for c, d in drawn]) + np.asarray(s0.calculate("employment_income", year))[1::2]
    ben = np.asarray(s0.calculate("social_security_income", year))[1::2] + np.asarray(s0.calculate("rent_from_boarders_and_lodgers", year))[1::2]
    hand = np.maximum(0, gross + ben - t0 - n0)
    et = np.round(rng.uniform(0, 1, n) * rng.choice([300, 6000], n), 2)
    en = np.round(rng.uniform(0, 1, n) * rng.choice([100, 3000], n), 2)
    ent = net([{**c, **d, "income_tax": float(a), "national_insurance": float(b)} for (c, d), a, b in zip(drawn, et, en)], year, country, **kw)
    pay = lambda e, a, b: np.clip(e - (a - b), 0, e)
    hand_e = np.maximum(0, gross + ben - pay(np.maximum(0, et - 0), t1 + c1, t0) - pay(en, n1, n0))
    res = []
    for label, x, y in [("disregarded", plain, also), ("hand", plain, hand), ("entered", ent, hand_e)]:
        j = int(np.argmax(np.abs(x - y)))
        res.append(f"{label} {abs(x[j]-y[j]):.4f}")
        if abs(x[j] - y[j]) > 0.02:
            res.append(f"[{x[j]:.2f} vs {y[j]:.2f} {drawn[j]} t {t0[j]:.2f} {t1[j]:.2f} n {n0[j]:.2f} {n1[j]:.2f} e {et[j]} {en[j]}]")
    return f"{year} {country} big={big} reform={bool(reform)}: " + "; ".join(res)


def test_drawn():
    out = []
    jobs = [(y, "ENGLAND", False, None) for y in (2015, 2019, 2022, 2024, 2025, 2026, 2027, 2029, 2030)]
    jobs += [(2026, c, False, None) for c in ("SCOTLAND", "WALES", "NORTHERN_IRELAND")]
    jobs += [(2026, "ENGLAND", True, None), (2026, "SCOTLAND", True, None), (2026, ["ENGLAND", "SCOTLAND", "WALES"], False, None), (2026, "ENGLAND", False, REFORM)]
    for y, c, b, r in jobs:
        try:
            out.append(compare(y, c, b, r))
        except Exception as e:
            out.append(f"{y} {c} {b} {bool(r)} ERROR {type(e).__name__} {str(e)[:300]}")
    raise AssertionError("\n" + "\n".join(out))


def test_alone_and_side_effects():
    rng = np.random.default_rng(5)
    kids = [{**c, **d} for c, d in (draw(rng) for _ in range(12))]
    together = net(kids, 2026, "ENGLAND")
    alone = np.array([net([k], 2026, "ENGLAND")[0] for k in kids])
    s = sim(kids, 2026, "ENGLAND")
    names = ["income_tax", "national_insurance", "social_security_income", "statutory_sick_pay", "household_net_income", "childcare_grant"]
    before = [np.array(s.calculate(n, 2026)) for n in names]
    s.calculate("student_support_child_net_income", 2026)
    after = [np.array(s.calculate(n, 2026)) for n in names]
    s2 = sim(kids, 2026, "ENGLAND")
    s2.calculate("student_support_child_net_income", 2026)
    first = [np.array(s2.calculate(n, 2026)) for n in names]
    raise AssertionError("\nalone max diff %r; side effects %r %r; branches %r" % (
        float(np.abs(together - alone).max()), [bool((a == b).all()) for a, b in zip(before, after)], [bool((a == b).all()) for a, b in zip(before, first)], list(s.branches)))


def test_more():
    out = []
    K = dict(age=5, childcare_expenses=15000)
    B = dict(age=17, current_education="UPPER_SECONDARY", employment_income=15000)
    P = dict(age=40, is_parent=True)
    F = dict(S, maintenance_loan_in_higher_education=True, childcare_grant_full_time_student=True)
    LSR = {"gov.simulation.labour_supply_responses.substitution_elasticity": {"2020-01-01.2035-12-31": 0.25}, "gov.simulation.labour_supply_responses.income_elasticity": {"2020-01-01.2035-12-31": -0.05}, "gov.hmrc.income_tax.rates.uk[0].rate": {"2020-01-01.2035-12-31": 0.25}}
    def one(name, people, year=2026, ask=("childcare_grant", "student_support_child_net_income", "dependants_grants_partner_income"), then=None, **kw):
        ids = [f"p{i}" for i in range(len(people))]
        try:
            s = Simulation(situation=dict(people={n: {k: {year: v} for k, v in p.items()} for n, p in zip(ids, people)}, benunits=dict(b=dict(members=ids)), households=dict(h=dict(members=ids, country={year: "ENGLAND"}))), **kw)
            out.append(name + " | " + " | ".join(f"{a}: " + ",".join(f"{float(x):.2f}" for x in s.calculate(a, then or year)) for a in ask))
        except Exception as e:
            out.append(f"{name} ERROR {type(e).__name__} {str(e)[:300]}")
    W = dict(P, employment_income=15000)
    one("partner 15000", [F, W, K])
    one("partner trading loss 3000", [F, dict(W, trading_loss=3000), K])
    one("partner maintenance paid, class 3, entered tax", [F, dict(W, maintenance_expenses=1000, ni_class_3=500, income_tax=300), K])
    one("partner negative profit", [F, dict(W, self_employment_income=-3000), K])
    one("partner ssp 1000", [F, dict(W, statutory_sick_pay=1000), K])
    one("partner personal pension 1000", [F, dict(W, personal_pension_contributions=1000), K])
    for r in (None, LSR):
        kw = dict(reform=r) if r else {}
        ask = ("childcare_grant", "student_support_child_net_income", "employment_income", "household_net_income")
        one(f"lsr={bool(r)} plain", [F, K, B], ask=ask, **kw)
        one(f"lsr={bool(r)} esa", [F, K, dict(B, esa_contrib_reported=2000)], ask=ask, **kw)
        one(f"lsr={bool(r)} partner, net income first", [F, dict(W, employment_income=12000), K, dict(B, esa_contrib_reported=2000, employment_income=3000)], ask=ask[::-1], **kw)
    one("2027 from 2026 plain", [F, K, B], then=2027)
    one("2027 from 2026 esa ssp entered ni", [F, K, dict(B, esa_contrib_reported=2000, statutory_sick_pay=500, national_insurance=300)], then=2027)
    one("child 70000", [F, K, dict(B, employment_income=70000)], ask=("student_support_child_net_income", "income_tax", "income_tax_charges", "national_insurance"))
    one("child 70000 entered tax", [F, K, dict(B, employment_income=70000, income_tax=15000)], ask=("student_support_child_net_income", "income_tax", "income_tax_charges", "national_insurance"))
    one("child 12000 trade, reductions", [F, K, dict(B, self_employment_income=9000, other_tax_credits=200, esa_contrib_reported=3000)], ask=("student_support_child_net_income", "income_tax", "income_tax_reductions", "national_insurance"))
    one("two children of 16 and 18 with esa", [F, K, dict(B, age=16, esa_contrib_reported=2000), dict(B, age=18, incapacity_benefit_reported=900)])
    one("student in parents' home", [dict(P, age=50, employment_income=30000), dict(F, age=19, is_parent=False, current_education="TERTIARY"), dict(B, age=16)])
    raise AssertionError("\n" + "\n".join(out))
