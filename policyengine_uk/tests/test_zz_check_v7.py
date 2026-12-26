"""Throwaway: an independent working of student loan repayments for drawn households."""
import random
import numpy as np, pytest
from policyengine_uk import Simulation
from policyengine_uk.utils.single_precision import whole_pence

PLANS = ["PLAN_1", "PLAN_2", "PLAN_4", "PLAN_5", "POSTGRADUATE"]
T1 = {2015: 17335, 2016: 17495, 2017: 17775, 2018: 18330, 2019: 18935, 2020: 19390, 2021: 19895, 2022: 20195, 2023: 22015, 2024: 24990, 2025: 26065, 2026: 26900}
T2 = {2015: 21000, 2016: 21000, 2017: 21000, 2018: 25000, 2019: 25725, 2020: 26575, 2021: 27295, 2022: 27295, 2023: 27295, 2024: 27295, 2025: 28470, 2026: 29385}
T4 = {2021: 25000, 2022: 25375, 2023: 27660, 2024: 31395, 2025: 32745, 2026: 33795}
FILED, P60, CH = "files_tax_return", "student_loan_payroll_deductions", "owned_company_intermediary_earnings_chapter"
REGIONS = ["LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND", "NORTH_WEST"]
UN = ("taxable_property_income", "taxable_savings_interest_income", "taxable_dividend_income", "taxable_miscellaneous_income")
SUM = 1 << 14  # rent and other untaxed income reach 2,500 only together


def draw(y, n=75):
    r = random.Random(77000 + y)
    m = lambda a, b: round(r.uniform(a, b), 2)

    def adult(lo, hi):
        N = r.random
        p = {"age": r.randint(lo, hi)}
        if N() < 0.88:
            p["student_loan_plan"] = r.choice(PLANS)
        old = p["age"] >= 66
        if N() < (0.35 if old else 0.82):
            p["employment_income"] = r.choice([m(500, 30000), m(20000, 70000), m(20000, 70000), m(60000, 160000), m(94000, 106000), 30000.0])
        pay = p.get("employment_income", 0)
        for name, q in dict(statutory_maternity_pay=0.04, statutory_sick_pay=0.05).items():
            if N() < q:
                p[name] = m(100, 6000)
        u = N()
        if u < 0.2:
            p["self_employment_income"] = r.choice([m(1, 2000), 1000, 1000.01, m(1000, 40000), m(20000, 120000)])
            if N() < 0.3:
                p["capital_allowances"] = m(100, 6000)
            if N() < 0.2:
                p["loss_relief"] = m(100, 20000)
        elif u < 0.32:
            p["trading_loss"] = r.choice([m(100, 45000), 1000])
        elif u < 0.4:
            p["self_employment_gross_receipts"] = r.choice([m(100, 5000), 1000, 1001, 3000, 3001, m(1000, 60000)])
        if old and N() < 0.85:
            p["state_pension_reported"] = m(2000, 11500)
        if N() < (0.7 if old else 0.15):
            p["private_pension_income"] = m(300, 60000)
        for name, q in dict(savings_interest_income=0.25, dividend_income=0.2, property_income=0.25, miscellaneous_income=0.2, other_investment_income=0.05).items():
            if N() < q:
                p[name] = r.choice([m(1, 2500), m(1000, 2499), 1999.99, 2000.01, 2499.99, 2500, 2501, 9999, 10000, m(2000, 12000), m(2000, 60000)])
        if "property_income" in p and N() < 0.3:
            p["property_rental_income"] = round(p["property_income"] + r.choice([m(0, 3000), m(4000, 14000)]), 2)
        for name, q in dict(personal_pension_contributions=0.25, employee_pension_contributions=0.25, pension_contributions_via_salary_sacrifice=0.12, employer_pension_contributions=0.15).items():
            if N() < q:
                p[name] = r.choice([m(50, 5000), m(1000, 40000), 3600, 2000.01, m(20000, 90000)])
        if p.get("pension_contributions_via_salary_sacrifice", 0) > pay:
            del p["pension_contributions_via_salary_sacrifice"]
        if N() < 0.07 and pay > 6000:
            p["payroll_giving"] = m(20, 2900)
        if N() < 0.2 and pay > 12000:
            p["employment_expenses"] = r.choice([2500, 2500.01, 2501, 3000, m(100, 2500), m(100, 11000)])
        for name, q in dict(esa_contrib_reported=0.05, incapacity_benefit=0.03, jsa_contrib_reported=0.05).items():
            if N() < q:
                p[name] = m(50, 5000)
        for name, q, a in (("capital_gains", 0.06, [m(0, 20000), 3000, 3001]), ("sublet_income", 0.06, [7500, 7501, m(2000, 12000)]), ("company_car_benefit", 0.05, [m(500, 12000)]), ("gift_aid", 0.05, [m(10, 4000)]), ("care_hours", 0.05, [40]), ("student_loan_balance", 0.12, [m(1, 3000), m(1000, 60000), 0]), (FILED, 0.06, [True, False]), (P60, 0.06, [0, m(1, 3000), -1])):
            if N() < q:
                p[name] = r.choice(a)
        if N() < 0.05 and pay:
            p[CH] = r.choice(["CHAPTER_8", "CHAPTER_9", "CHAPTER_10"])
        return p

    homes = []
    for _ in range(n):
        kids = [{"age": r.randint(0, 15)} for _ in range(r.randint(0, 3))]
        units = {
            "one": lambda: [[adult(17, 65)] + kids],
            "couple": lambda: [[adult(20, 65), adult(20, 70)] + kids],
            "grown": lambda: [[adult(42, 65), adult(42, 65)], [adult(18, 28)], [adult(18, 28)]],
            "two": lambda: [[adult(20, 50), adult(20, 50)] + kids, [adult(20, 60), adult(20, 60)]],
            "old": lambda: [[adult(66, 90), adult(60, 90)]],
        }[r.choice(["one", "couple", "grown", "two", "old"])]()
        homes.append((r.choice(REGIONS), units))
    return homes


def sweep(y):
    """Rent beside other untaxed income, each under its own amount and over it."""
    homes, k = [], 0
    for wage in (0, 24000, 31000, 40000, 62000, 98000):
        for rent, tips in ((1500, 1500), (2400, 2400), (1300, 1300), (2500, 2499), (2000, 499), (2000, 500), (2499.99, 2499.99), (0, 2499), (-500, 2499)):
            for more in ({}, {"savings_interest_income": 6000}):
                k += 1
                homes.append((REGIONS[k % 5], [[{"age": 40, "student_loan_plan": PLANS[(k + y) % 5], "property_income": rent, "miscellaneous_income": tips, "employment_income": wage, **more}]]))
    return homes


def situation(homes, y):
    P, B, H, people = {}, {}, {}, []
    for i, (region, units) in enumerate(homes):
        everyone = []
        for j, unit in enumerate(units):
            names = []
            for k, p in enumerate(unit):
                name = f"p{i}_{j}_{k}"
                P[name] = {a: {y: b} for a, b in p.items()}
                names.append(name)
                people.append(p)
            B[f"b{i}_{j}"] = {"members": names}
            everyone += names
        H[f"h{i}"] = {"members": everyone, "region": {y: region}}
    return {"people": P, "benunits": B, "households": H}, people


cent = lambda x: int(round(float(x) * 100))


def reasons(y, p, i, c, profit, loss_used):
    inp = lambda n: cent(p.get(n, 0))
    got = lambda n: cent(c[n][i])
    room = got("taxable_rent_a_room_income")
    rent = inp("property_income") + room - got("deductible_property_finance_costs")
    tips = inp("miscellaneous_income")
    exempt = {2015: 11100, 2016: 11100, 2017: 11300, 2018: 11700, 2019: 12000, 2020: 12300, 2021: 12300, 2022: 12300, 2023: 6000}.get(y, 3000)
    cap = 10000000 if y <= 2022 else 15000000 if y == 2023 else 10**15
    allowance = 0 if y < 2017 else 100000 if y < 2027 else 300000
    takings = max(inp("self_employment_gross_receipts"), inp("self_employment_income"))
    no_paye = got("taxable_employment_income") + inp("private_pension_income") <= 0
    tests = [
        bool(p.get(FILED)), profit > 0 or loss_used > 0 or takings > allowance, rent > 250000 or room > 0 or inp("property_rental_income") > 1000000,
        inp("savings_interest_income") + inp("other_investment_income") + inp("dividend_income") >= 1000000, tips >= 250000,
        inp("capital_gains") > exempt * 100, y <= 2023 and got("CB_HITC") > 0, got("total_income") + inp("employment_expenses") > cap,
        y <= 2027 and inp("employment_expenses") > 250000, got("pension_annual_allowance_chargeable_amount") > 0,
        p.get(CH) in ("CHAPTER_8", "CHAPTER_10"), y == 2015 and no_paye and got("state_pension") > got("personal_allowance"),
    ]
    why = sum(1 << n for n, t in enumerate(tests) if t)
    if not why and tips > 0 and max(rent, 0) + tips >= 250000:
        why = SUM
    return why


def law(y, p, i, c, limits):
    """(repayment in pence, reasons), from the inputs."""
    inp = lambda n: cent(p.get(n, 0))
    got = lambda n: cent(c[n][i])
    plan = p.get("student_loan_plan")
    if plan is None:
        return 0, 0
    t = {"PLAN_1": T1, "PLAN_2": T2, "PLAN_4": T4, "PLAN_5": {k: 25000 for k in range(2015, 2027)}, "POSTGRADUATE": {k: 21000 for k in range(2015, 2027)}}[plan].get(y)
    t = cent(t if t is not None else limits(plan))
    rate = 6 if plan == "POSTGRADUATE" else 9
    wage = inp("employment_income") if y < 2029 else got("employment_income")
    stat = sum(inp(n) for n in ("statutory_sick_pay", "statutory_maternity_pay", "statutory_paternity_pay"))
    extra = max(0, inp("pension_contributions_via_salary_sacrifice") - 200000) if y >= 2029 else 0
    class_1 = wage + stat + extra
    payroll = 12 * 100 * (rate * max(0, class_1 - t) // (100 * 12 * 100))
    if p.get(CH) == "CHAPTER_10":
        payroll = 0
    if p.get(P60, -1) >= 0:
        payroll = inp(P60)
    s = inp("self_employment_income")
    profit = max(0, s - inp("capital_allowances"))
    if s <= (0 if y < 2017 else 100000 if y < 2027 else 300000):
        profit = 0
    loss_used = got("trade_loss_relief_against_general_income")
    why = reasons(y, p, i, c, profit, loss_used)
    car = inp("company_car_benefit")
    job = max(0, wage + stat + car - inp("payroll_giving") - inp("employment_expenses"))
    U = sum(got(n) for n in UN) + inp("jsa_contrib_reported")
    others = inp("private_pension_income") + got("state_pension") + got("carers_allowance") + got("carer_support_payment") + got("scottish_carer_supplement") + got("widowed_parents_allowance")
    earnings = job + profit
    own, work = inp("personal_pension_contributions"), inp("employee_pension_contributions")
    relief = min(own + work, max(earnings, min(360000, earnings + own))) if p["age"] < 75 else 0
    income = job - min(job, car) + max(0, profit - inp("loss_relief")) + others
    total = max(0, income + (U if U > 200000 else 0) - loss_used - relief)
    due = max(payroll, rate * max(0, total - t) / 100) if why else payroll
    if plan == "PLAN_5" and y < 2026:
        due = 0
    b = inp("student_loan_balance")
    return (min(due, b) if b > 0 else due), why


def before(get, y, plans, p):
    """The formula of db1d9e68."""
    donation = get("payroll_giving")
    bik = np.minimum(get("taxable_employment_income") + donation, get("benefits_in_kind"))
    names = (*UN, "jsa_contrib")
    un = sum(get(n) for n in names)
    pence = sum(whole_pence(get(n)) for n in names)
    left = np.where(pence > 200000, 0, un) + get("incapacity_benefit") + get("esa_contrib_reported")
    income = np.maximum(get("net_income") + donation - bik - left, 0)
    t = np.array([float(getattr(p.thresholds, q.lower())) if q else np.inf for q in plans])
    due = get("student_loan_repayment_rate") * np.maximum(0, income - t)
    due = np.where([q != "PLAN_5" or y >= 2026 for q in plans], due, 0)
    b = np.maximum(0, get("student_loan_balance"))
    return np.where(b > 0, np.minimum(due, b), due)


@pytest.mark.parametrize("y", range(2015, 2031))
def test_draw(y):
    homes = draw(y) + sweep(y)
    S, people = situation(homes, y)
    sim = Simulation(situation=S)
    get = lambda n: np.asarray(sim.calculate(n, y), float)
    names = "employment_income taxable_employment_income trade_loss_relief_against_general_income state_pension carers_allowance carer_support_payment scottish_carer_supplement widowed_parents_allowance taxable_rent_a_room_income deductible_property_finance_costs CB_HITC total_income pension_annual_allowance_chargeable_amount personal_allowance".split() + list(UN)
    c = {n: get(n) for n in names}
    leaf = sim.tax_benefit_system.parameters(f"{y}-04-30").gov.hmrc.student_loans
    L = [law(y, p, i, c, lambda plan: float(getattr(leaf.thresholds, plan.lower()))) for i, p in enumerate(people)]
    new = get("student_loan_repayment") * 100
    old = before(get, y, [p.get("student_loan_plan") for p in people], leaf) * 100
    due, why = np.array([l[0] for l in L], float), np.array([l[1] for l in L])
    off_new, off_old = abs(new - due), abs(old - due)
    both = why == SUM
    borrower = np.array(["student_loan_plan" in p for p in people])
    bad, worse = off_new > 1.5, off_new > off_old + 1.5
    out = [f"@{y} homes {len(homes)} borrowers {borrower.sum()} old-wrong {(off_old > 1.5).sum()} new-wrong {bad.sum()} (sum rule {(bad & both).sum()}) further {worse.sum()} (sum rule {(worse & both).sum()}, most {max([0, *((off_new - off_old)[worse & both])]) / 100:.2f})"]
    mixed = np.array(["age" in p and p.get("student_loan_balance") is None for p in people])
    gap = (off_new - off_old)[worse & both]
    out[0] += f" median {np.median(gap) / 100 if len(gap) else 0:.2f} moved {(abs(new - old) > 1.5).sum()} drawn homes further {len({i for i in np.flatnonzero(worse) if i < len(people) - 108})}"
    for tag, mask in (("OTHER", bad & ~both), ("SUM", worse & both)):
        for i in sorted(np.flatnonzero(mask), key=lambda i: -(off_new - off_old)[i])[: 4 if tag == "OTHER" else 1]:
            p = {k: v for k, v in people[i].items()}
            out.append(f"@{y} {tag} new {new[i] / 100:.2f} old {old[i] / 100:.2f} law {due[i] / 100:.2f} why {why[i]} {p}")
    pytest.fail("\n".join(out), pytrace=False)


e, s, pp, ec, er, pen = "employment_income", "self_employment_income", "personal_pension_contributions", "employee_pension_contributions", "employer_pension_contributions", "private_pension_income"
sav, div, rent, exp, tips = "savings_interest_income", "dividend_income", "property_income", "employment_expenses", "miscellaneous_income"
ROWS = [
    (2025, 1, {e: 26000, pen: 60000}, 5394.15, 0), (2025, 2, {s: 35000, pp: 4000}, 587.70, 227.70), (2025, 1, {s: 100000, pp: 60000}, 6654.15, 1254.15),
    (2025, 1, {e: 40000, sav: 9000}, 2064.15, 1248), (2027, 1, {e: 30000}, 179.55, 168), (2027, 6, {e: 21120}, 7.20, 0), (2026, 5, {e: 20000, s: 20000, pp: 4000}, 1350, 990),
    (2026, 5, {e: 30000, exp: 3000}, 180, 444), (2029, 2, {e: 30000, "pension_contributions_via_salary_sacrifice": 6000}, 51.03, 408), (2025, 2, {e: 60000, s: 1500, pp: 20000}, 2972.70, 2832),
    (2025, 2, {e: 60000, pp: 20000}, 2837.70, 2832), (2025, 2, {e: 40000, s: 1500, ec: 4000}, 1172.70, 1032), (2025, 2, {e: 40000, "trading_loss": 10000}, 137.70, 1032),
    (2025, 2, {e: 20000, rent: 60000}, 4637.70, 4637.70), (2026, 5, {e: 40000, rent: 2500}, 1575, 1344), (2026, 5, {e: 40000, rent: 2501}, 1575.09, 1575.09), (2026, 5, {e: 40000, sav: 9999}, 2249.91, 1344),
    (2026, 5, {e: 40000, sav: 10000}, 2250, 2250), (2025, 1, {e: 40000, exp: 3000, pen: 20000}, 2784.15, 2784.15), (2026, 5, {e: 40000, sav: 6000, exp: 2500}, 1665, 1344), (2026, 5, {e: 40000, sav: 6000, exp: 2501}, 1664.91, 1664.91),
    (2025, 1, {e: 80000, sav: 5000, er: 60000}, 5304.15, 4848), (2025, 1, {e: 80000, sav: 5000, er: 65000}, 5304.15, 5304.15), (2025, 1, {e: 40000, pen: 20000, "self_employment_gross_receipts": 6000}, 3054.15, 3054.15),
    (2025, 1, {e: 40000, sav: 5000, CH: "CHAPTER_10"}, 1704.15, 1704.15), (2025, 2, {e: 60000, pp: 20000, CH: "CHAPTER_10", P60: 2376}, 2837.70, 2376), (2025, 2, {e: 60000, pp: 20000, CH: "CHAPTER_10"}, 2837.70, 1037.70),
    (2025, 2, {e: 40000, "trading_loss": 10000, P60: 0}, 137.70, 137.70), (2025, 2, {e: 20000, pen: 30000, FILED: True}, 1937.70, 1937.70), (2025, 2, {e: 20000, pen: 30000}, 1937.70, 0),
    # the sum of untaxed income: rent and tips
    (2026, 5, {e: 40000, rent: 2400, tips: 2400}, 0, 0), (2016, 1, {e: 40000, rent: 1500, tips: 1500}, 0, 0), (2016, 1, {e: 40000, rent: 2499, tips: 2499}, 0, 0), (2025, 2, {e: 40000, rent: 2400, tips: 2400}, 0, 0), (2025, 2, {e: 40000, rent: 2400, tips: 2400, FILED: True}, 0, 0),
    (2026, 5, {e: 40000, rent: 1250, tips: 1250}, 0, 0), (2026, 5, {e: 40000, rent: 1300, tips: 1100, sav: 9000}, 0, 0), (2026, 5, {e: 40000, rent: 1400, tips: 1100, sav: 9000}, 0, 0), (2026, 5, {e: 40000, rent: 2500}, 0, 0),
]


def test_named():
    out = []
    for y, plan, inputs, was, now in ROWS:
        q = {1: "PLAN_1", 2: "PLAN_2", 5: "PLAN_5", 6: "POSTGRADUATE"}[plan]
        sim = Simulation(situation=situation([("LONDON", [[{"age": 38, "student_loan_plan": q, **inputs}]])], y)[0])
        get = lambda n: np.asarray(sim.calculate(n, y), float)
        leaf = sim.tax_benefit_system.parameters(f"{y}-04-30").gov.hmrc.student_loans
        new, old = get("student_loan_repayment")[0], before(get, y, [q], leaf)[0]
        ok = abs(new - now) < 0.006 and abs(old - was) < 0.006
        if not ok:
            out.append(f"@N {y} {q} {inputs} old {old:.2f} new {new:.2f} (description {was} {now})")
    pytest.fail("\n".join([f"@N rows {len(ROWS)}", *out]), pytrace=False)


def test_carry():
    """An entry for 2025 alone, asked for in 2026."""
    out = []
    for label, extra in (
        ("files 2025 only", {FILED: {2025: True}, pen: {2025: 30000, 2026: 30000}, e: {2025: 20000, 2026: 20000}}),
        ("files none", {pen: {2025: 30000, 2026: 30000}, e: {2025: 20000, 2026: 20000}}),
        ("P60 0 in 2025 only, 60,000 of pay in 2026", {P60: {2025: 0}, e: {2025: 40000, 2026: 60000}}),
        ("P60 1032 in 2025 only, 60,000 of pay in 2026", {P60: {2025: 1032}, e: {2025: 40000, 2026: 60000}}),
        ("no P60, 60,000 of pay in 2026", {e: {2025: 40000, 2026: 60000}}),
    ):
        person = {"age": {2025: 38, 2026: 39}, "student_loan_plan": {2025: "PLAN_2", 2026: "PLAN_2"}, **extra}
        sim = Simulation(situation={"people": {"a": person}, "benunits": {"b": {"members": ["a"]}}, "households": {"h": {"members": ["a"], "region": {2025: "LONDON", 2026: "LONDON"}}}})
        out.append(f"@C {label}: 2025 {sim.calculate('student_loan_repayment', 2025)[0]:.2f} 2026 {sim.calculate('student_loan_repayment', 2026)[0]:.2f}")
    pytest.fail("\n".join(out), pytrace=False)
