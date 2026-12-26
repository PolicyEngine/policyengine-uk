"""Throwaway: what moves between the parent commit and the repair, for made-up households."""
import collections, json, math, random
from pathlib import Path
import numpy as np, pytest
from policyengine_uk import Simulation
from policyengine_uk.utils import student_loan_interest
from policyengine_uk.utils.single_precision import whole_pence
from policyengine_uk.utils.student_loans import BENEFITS_NEVER_COUNTED, UNEARNED_INCOME

HERE = Path(__file__).parent
PLANS = ["PLAN_1", "PLAN_2", "PLAN_4", "PLAN_5", "POSTGRADUATE"]
KEYS = dict(PLAN_1="plan_1", PLAN_2="plan_2", PLAN_4="plan_4", PLAN_5="plan_5", POSTGRADUATE="postgraduate")
max_, min_, where = np.maximum, np.minimum, np.where


OLD = {}
exec((HERE / "old_student_loans.txt").read_text(), OLD)
old_income = OLD["student_loan_income"]


def own(seed, count, both=False):
    r = random.Random(seed); homes = []
    m = lambda a, b: round(r.uniform(a, b), 2)
    def adult(lo, hi, loan=0.75):
        p = {"age": r.randint(lo, hi)}
        old = p["age"] >= 66
        if r.random() < (0.25 if old else 0.8): p["employment_income"] = r.choice([m(3000, 30000), m(20000, 60000), m(50000, 180000), 30000, 40000])
        if r.random() < 0.3: p["self_employment_income"] = r.choice([m(1, 1500), 1000, m(1000, 30000), m(20000, 90000)])
        elif r.random() < 0.08: p["trading_loss"] = m(100, 20000)
        if r.random() < 0.06: p["loss_relief"] = m(100, 20000)
        if old or r.random() < 0.08: p["private_pension_income"] = m(500, 45000)
        if old and r.random() < .8: p["state_pension_reported"] = m(3000, 11000)
        for n, q in dict(savings_interest_income=.25, dividend_income=.2, property_income=.2, miscellaneous_income=.08).items():
            if r.random() < q: p[n] = r.choice([m(1, 2500), 2000, 2000.01, m(2000, 30000)])
        for n, q in dict(personal_pension_contributions=.25, employee_pension_contributions=.25, pension_contributions_via_salary_sacrifice=.15).items():
            if r.random() < q: p[n] = m(100, 12000)
        if both:
            p.pop("self_employment_income", None); p.pop("trading_loss", None)
            p["employment_income"] = r.choice([m(24000, 45000), m(28000, 70000), 37000, 40000, 60000])
            if r.random() < .75: p["self_employment_income"] = r.choice([m(1001, 6000), 1500, m(1000, 25000)])
            else: p["trading_loss"] = m(100, 20000)
            if r.random() < .6: p[r.choice(["personal_pension_contributions", "employee_pension_contributions"])] = r.choice([m(100, 25000), 1500, 4000])
        if r.random() < .06: p["payroll_giving"] = m(50, 1500)
        if r.random() < .06: p["employment_expenses"] = m(50, 3000)
        if r.random() < .05: p["statutory_sick_pay"] = m(100, 3000)
        if r.random() < .04: p["esa_contrib_reported"] = m(100, 5000)
        if r.random() < .06: p["jsa_contrib_reported"] = r.choice([-500, -500, m(100, 3000)])
        if r.random() < .03: p["incapacity_benefit"] = r.choice([-500, m(100, 3000)])
        if r.random() < .05: p["company_car_benefit"] = m(500, 9000)
        if r.random() < .05: p["gift_aid"] = m(10, 3000)
        if r.random() < loan:
            p["student_loan_plan"] = r.choice(PLANS)
            if r.random() < .2: p["student_loan_balance"] = m(10, 30000)
        return p
    for i in range(count):
        kind = r.choice(["single", "couple", "pensioners", "grown child", "two families", "lone parent"])
        kids = [{"age": r.randint(0, 15)} for _ in range(r.randint(1, 3))]
        u = {"single": lambda: [[adult(20, 64)]], "couple": lambda: [[adult(22, 64), adult(22, 64)] + (kids if r.random() < .5 else [])],
             "pensioners": lambda: [[adult(66, 85), adult(60, 85)]], "grown child": lambda: [[adult(42, 64), adult(42, 64)], [adult(19, 28)]],
             "two families": lambda: [[adult(22, 50), adult(22, 50)] + kids, [adult(22, 60)]], "lone parent": lambda: [[adult(22, 50)] + kids]}[kind]()
        region = r.choice(["SCOTLAND", "WALES", "NORTHERN_IRELAND", "LONDON", "NORTH_EAST", "SOUTH_WEST"])
        homes.append({"id": f"o{i}", "kind": kind, "units": [{"people": x, "inputs": {}} for x in u],
                      "inputs": {"region": region, "tenure_type": r.choice(["RENT_PRIVATELY", "OWNED_OUTRIGHT"]), "savings": r.choice([0, 5000, 20000]), "rent": 0}})
    return homes


def situation(homes, y):
    P, B, H, people = {}, {}, {}, []
    for h in homes:
        allp = []
        for j, u in enumerate(h["units"]):
            ms = []
            for i, p in enumerate(u["people"]):
                n = f"p{h['id']}_{j}_{i}"; P[n] = {k: {str(y): v} for k, v in p.items()}; ms.append(n); people.append((h, p))
            B[f"b{h['id']}_{j}"] = {"members": ms, **{k: {str(y): v} for k, v in u["inputs"].items()}}; allp += ms
        H[f"h{h['id']}"] = {"members": allp, **{k: {str(y): v} for k, v in h["inputs"].items()}}
    return {"people": P, "benunits": B, "households": H}, people


LAST = []


def law(sim, y, p, i, c, T):
    """Worked out apart from the model's own formula, in exact pence, from the inputs where it can be."""
    plan = p.get("student_loan_plan")
    if not plan or (plan == "PLAN_5" and y < 2026):
        LAST[:] = [0, None]; return 0
    pc = lambda n: round(float(c[n][i]) * 100)
    inp = lambda n: round(p.get(n, 0) * 100)
    t, rate = round(T[KEYS[plan]] * 100), (6 if plan == "POSTGRADUATE" else 9)
    # gross profit: the trading allowance is £1,000 from 2017-18
    sac = max(0, inp("pension_contributions_via_salary_sacrifice") - 200000) if y >= 2029 else 0
    e = pc("employment_income") + inp("statutory_sick_pay") + sac
    payroll = 12 * (rate * max(0, e - t) // 120000)
    reg29 = None
    profit = max(0, inp("self_employment_income") - pc("trading_allowance_deduction"))
    lossrel = pc("trade_loss_relief_against_general_income")
    if profit > 0 or lossrel > 0:
        jsa = pc("jsa_contrib"); un = max(0, jsa) + pc("taxable_property_income") + pc("taxable_savings_interest_income") + pc("taxable_dividend_income") + pc("taxable_miscellaneous_income")
        wages = pc("employment_income") + inp("statutory_sick_pay") - inp("payroll_giving") - inp("employment_expenses")
        gross = max(0, wages + inp("company_car_benefit")); w = gross - min(gross, inp("company_car_benefit"))
        earn = w + max(0, profit - inp("loss_relief")) + pc("taxable_pension_income") + pc("taxable_social_security_income") - pc("esa_contrib_reported") - pc("incapacity_benefit") - jsa
        limit = max(gross + profit, min(360000, gross + profit + inp("personal_pension_contributions")))
        rel = min(inp("personal_pension_contributions") + inp("employee_pension_contributions"), limit) if p["age"] < 75 else 0
        total = earn + (un if un > 200000 else 0) - lossrel - rel
        reg29 = rate * max(0, total - t) / 10000
    # A return adds the difference where its figure is more, and pays nothing back.
    due = payroll if reg29 is None or payroll > reg29 else reg29
    b = p.get("student_loan_balance", 0)
    LAST[:] = [payroll, reg29]
    return min(due, b) if b > 0 else due


SETS = {"own-a": lambda: own(251225, 330), "own-b": lambda: own(442009, 330), "own-both": lambda: own(77123, 120, True),
        "second": lambda: json.loads((HERE / "income-second-income.json").read_text()), "pensions": lambda: json.loads((HERE / "income-pensions.json").read_text())}
YEARS = list(range(2015, 2031))
NAMES = "employment_income trading_allowance_deduction trade_loss_relief_against_general_income taxable_property_income taxable_savings_interest_income taxable_dividend_income taxable_miscellaneous_income taxable_pension_income taxable_social_security_income esa_contrib_reported pension_contributions_relief ni_class_1_income net_income student_loan_repaid_through_tax_return jsa_contrib incapacity_benefit benefits_in_kind employment_benefits".split()


@pytest.mark.parametrize("name", SETS)
def test_compare(name):
    homes = SETS[name](); kinds = {}; other = collections.Counter(); bad = []; tot = collections.Counter(); hk = collections.Counter(); peak = {}
    for y in YEARS:
        S, people = situation(homes, y)
        new = Simulation(situation=S); old = Simulation(situation=S)
        import copy
        a = np.asarray(new.calculate("student_loan_repayment", y), float)
        assert new.tax_benefit_system.variables is not old.tax_benefit_system.variables
        var = copy.copy(old.tax_benefit_system.variables["student_loan_repayment"]); var.formulas = copy.copy(var.formulas)
        ns = {"__name__": "old"}; exec((HERE / "old_student_loan_repayment.txt").read_text(), ns); ns["student_loan_income"] = old_income
        for k in list(var.formulas): var.formulas[k] = ns["student_loan_repayment"].__dict__["formula"]
        old.tax_benefit_system.variables["student_loan_repayment"] = var
        for n in ("carers_allowance", "carer_support_payment"):
            ns = {}; exec((HERE / f"old_{n}.txt").read_text(), ns)
            w = copy.copy(old.tax_benefit_system.variables[n]); w.formulas = copy.copy(w.formulas)
            for k in list(w.formulas): w.formulas[k] = ns[n].__dict__["formula"]
            old.tax_benefit_system.variables[n] = w
        b = np.asarray(old.calculate("student_loan_repayment", y), float)
        keep = student_loan_interest.student_loan_income
        student_loan_interest.student_loan_income = old_income
        ib = np.asarray(old.calculate("plan_2_interest_rate", y), float)
        student_loan_interest.student_loan_income = keep
        ia = np.asarray(new.calculate("plan_2_interest_rate", y), float)
        c = {n: np.asarray(new.calculate(n, y), float) for n in NAMES}
        T = {k: float(new.tax_benefit_system.parameters.gov.hmrc.student_loans.thresholds.children[k](f"{y}-04-30")) for k in KEYS.values()}
        tot["people"] += len(people)
        for i, (h, p) in enumerate(people):
            if "student_loan_plan" not in p: assert a[i] == b[i] == 0; continue
            tot["borrower-years"] += 1
            l = law(new, y, p, i, c, T)
            if abs(a[i] - l) > 0.03: bad.append((y, round(a[i], 2), round(l, 2), round(b[i], 2), p))
            if abs(b[i] - l) > 0.03: tot["old wrong"] += 1
            if abs(b[i] - l) + 0.03 < abs(a[i] - l): tot["FURTHER"] += 1
            d = a[i] - b[i]
            pay, ret = LAST
            assert (ret is not None) == bool(c["student_loan_repaid_through_tax_return"][i]) or p["student_loan_plan"] == "PLAN_5" and y < 2026
            stands = ret is not None and pay > ret
            if ret is not None: tot["filers"] += 1; tot["filers with pay"] += p.get("employment_income", 0) > 0; tot["payroll stands"] += stands
            if stands and ret + 0.03 < b[i] < pay - 0.03: tot["old between"] += 1
            files = bool(c["student_loan_repaid_through_tax_return"][i])
            un = sum(c[n][i] for n in NAMES[3:7]) + max(0, c["jsa_contrib"][i])
            why = []
            if files:
                if c["pension_contributions_relief"][i] > 0: why.append("pension relief")
                if p.get("payroll_giving"): why.append("payroll giving")
                if stands and c["trade_loss_relief_against_general_income"][i] > 0: why.append("trading loss")
                if stands and p.get("employment_expenses"): why.append("expenses")
                if stands and c["ni_class_1_income"][i] > c["employment_income"][i] + p.get("statutory_sick_pay", 0) + .05: why.append("sacrifice>2000")
            else:
                if un > 2000: why.append("unearned>2000")
                if c["taxable_pension_income"][i] > 0 or abs(c["taxable_social_security_income"][i] - sum(c[n][i] for n in ("esa_contrib_reported", "jsa_contrib", "incapacity_benefit"))) > .01: why.append("pension/benefit")
                if p.get("employment_expenses"): why.append("expenses")
                if c["ni_class_1_income"][i] > c["employment_income"][i] + p.get("statutory_sick_pay", 0) + .05: why.append("sacrifice>2000")
            if min(c["jsa_contrib"][i], c["incapacity_benefit"][i]) < 0: why = ["NEGATIVE BENEFIT"]; tot["neg"] += 1
            key = ("STANDS" if stands else "return" if files else "payroll", "+".join(why) or ("pence" if not files else "nothing"))
            if abs(ia[i] - ib[i]) > 1e-7: tot["interest " + key[0]] += 1; peak["interest"] = max(peak.get("interest", 0), abs(ia[i] - ib[i]))
            if abs(d) < 0.005: tot["same"] += 1; continue
            hk[h["kind"]] += 1
            k = kinds.setdefault(key, [0, 0, 0.0, 0.0, set()])
            k[0 if d < 0 else 1] += 1; k[2] = min(k[2], d); k[3] = max(k[3], d); k[4].add(y)
        if y == 2026:
            for q in S["people"].values(): q["student_loan_repaid_through_tax_return"] = {str(y): True}
            z = np.asarray(Simulation(situation=S).calculate("student_loan_repayment", y), float) - a
            for i, (h, p) in enumerate(people):
                if not c["student_loan_repaid_through_tax_return"][i] and "student_loan_plan" in p:
                    tot["2026 payroll"] += 1; tot["2026 same if filed"] += abs(z[i]) < .005; tot["2026 within £12"] += abs(z[i]) <= 12; tot["2026 more if filed"] += z[i] > 12; tot["2026 less if filed"] += z[i] < -12
            peak["filed"] = (round(z.min(), 2), round(z.max(), 2), {k: v for k, v in people[int(z.argmax())][1].items()})
        if y in (2016, 2026, 2029):
            V = new.tax_benefit_system.variables
            for n in sorted(V):
                if n in ("plan_2_interest_rate", "student_loan_interest_rate", "student_loan_repaid_through_tax_return"): continue
                try: u, w = np.asarray(new.calculate(n, y)), np.asarray(old.calculate(n, y))
                except Exception: other["ERR"] += 1; continue
                if len(u) == len(people) and u.dtype.kind in "fiub":
                    neg = np.array([min(q.get("jsa_contrib_reported", 0), q.get("incapacity_benefit", 0)) < 0 for _, q in people])
                    if n in ("carers_allowance", "carer_support_payment"): assert (u[~neg] == w[~neg]).all()
                if u.dtype.kind in "fiub" and not np.allclose(u.astype(float), w.astype(float), atol=0.02, rtol=1e-6, equal_nan=True): other[n] += 1
                elif u.dtype.kind not in "fiub" and (u.astype(str) != w.astype(str)).any(): other[n] += 1
    def row(k):
        route, why = k; w = set(why.split("+"))
        if why == "NEGATIVE BENEFIT": return "negative"
        if route == "payroll":
            if why == "pence": return why
            if "sacrifice>2000" in w: return "sacrifice"
            if "expenses" in w: return "expenses"
            return why
        if route == "return": return why
        return "loss" if "trading loss" in w else "no loss: " + why
    rows = {}
    for k, v in kinds.items():
        q = rows.setdefault(k[0] + " " + row(k), [0, 0, 0.0, 0.0, 9999, 0])
        q[0] += v[0]; q[1] += v[1]; q[2] = round(min(q[2], v[2]), 2); q[3] = round(max(q[3], v[3]), 2); q[4] = min(q[4], *v[4]); q[5] = max(q[5], *v[4])
    out = ["SET " + name + " " + str(len(homes)) + " NOTLAW " + str(len(bad)), "TOT " + json.dumps({k: int(v) for k, v in tot.items()}), "FILED " + str(peak.get("filed"))[:300]]
    rr = [k + " | " + json.dumps(v) for k, v in rows.items()]
    out += ["ROW " + " ; ".join(rr[n:n + 3]) for n in range(0, len(rr), 3)] + ["BAD " + str(x)[:300] for x in bad[:4]]
    if name == "own-a": out.append("OTHER " + str(len(other)))
    pytest.fail("\n" + "\n".join(out), pytrace=False)
