"""Throwaway: an independent working of student loan repayments for drawn households."""
import base64, json, random, zlib
import numpy as np, pytest
from policyengine_uk import Simulation

PLANS = ["PLAN_1", "PLAN_2", "PLAN_4", "PLAN_5", "POSTGRADUATE"]
T1 = {2015: 17335, 2016: 17495, 2017: 17775, 2018: 18330, 2019: 18935, 2020: 19390, 2021: 19895, 2022: 20195, 2023: 22015, 2024: 24990, 2025: 26065, 2026: 26900}
T2 = {2015: 21000, 2016: 21000, 2017: 21000, 2018: 25000, 2019: 25725, 2020: 26575, 2021: 27295, 2022: 27295, 2023: 27295, 2024: 27295, 2025: 28470, 2026: 29385}
T4 = {2021: 25000, 2022: 25375, 2023: 27660, 2024: 31395, 2025: 32745, 2026: 33795}
FILES = "student_loan_repaid_through_tax_return"
FLAGS = True
INPUT = "files_tax_return"
REGIONS = ["LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND", "NORTH_WEST"]


def threshold(plan, y, model=None):
    t = {"PLAN_1": T1, "PLAN_2": T2, "PLAN_4": T4, "PLAN_5": {k: 25000 for k in range(2015, 2027)}, "POSTGRADUATE": {k: 21000 for k in range(2015, 2027)}}[plan].get(y)
    return t if t is not None else model(plan, y)


def draw(y, n=90):
    r = random.Random(41000 + y)
    m = lambda a, b: round(r.uniform(a, b), 2)
    homes = []

    def adult(lo, hi):
        p = {"age": r.randint(lo, hi)}
        if r.random() < 0.85:
            p["student_loan_plan"] = r.choice(PLANS)
        plan = p.get("student_loan_plan", "PLAN_1")
        old = p["age"] >= 66
        rate = 6 if plan == "POSTGRADUATE" else 9
        try:
            t = threshold(plan, y, lambda *_: 27000)
        except KeyError:
            t = 27000
        if r.random() < (0.35 if old else 0.8):
            k = r.randint(1, 200)
            on = round(t + 1200 * k / rate, 2)  # exactly k pounds a month
            p["employment_income"] = r.choice([m(500, 30000), m(20000, 70000), m(60000, 160000), t, t + 0.01, on, round(on - 0.01, 2), round(on + 0.01, 2)])
        for name, q in dict(statutory_maternity_pay=0.05, statutory_paternity_pay=0.04, statutory_sick_pay=0.05).items():
            if r.random() < q:
                p[name] = m(100, 6000)
        u = r.random()
        if u < 0.3:
            p["self_employment_income"] = r.choice([m(1, 2000), 1000, 1000.01, m(1000, 40000), m(20000, 120000)])
            if r.random() < 0.15:
                p["loss_relief"] = m(100, 20000)
            if r.random() < 0.1:
                p["capital_allowances"] = m(100, 5000)
        elif u < 0.42:
            p["trading_loss"] = r.choice([m(100, 45000), 0.01, 1000])
        if old and r.random() < 0.85:
            p["state_pension_reported"] = m(2000, 11500)
        if r.random() < (0.7 if old else 0.12):
            p["private_pension_income"] = m(300, 60000)
        for name, q in dict(savings_interest_income=0.25, dividend_income=0.2, property_income=0.2, miscellaneous_income=0.08).items():
            if r.random() < q:
                p[name] = r.choice([m(1, 2000), 1999.99, 2000, 2000.01, 1000, 1000.01, m(2000, 60000)])
        for name, q in dict(personal_pension_contributions=0.3, employee_pension_contributions=0.3, pension_contributions_via_salary_sacrifice=0.15, employer_pension_contributions=0.1).items():
            if r.random() < q:
                p[name] = r.choice([m(50, 5000), m(1000, 40000), 3600, 2000, 2000.01])
        for name, q in dict(payroll_giving=0.07, employment_expenses=0.08).items():
            if r.random() < q and p.get("employment_income", 0) > 6000:
                p[name] = m(20, 2900)
        for name, q in dict(esa_contrib_reported=0.05, incapacity_benefit=0.03, jsa_contrib_reported=0.06).items():
            if r.random() < q:
                p[name] = r.choice([m(50, 5000), m(50, 5000), -500, 0])
        N = r.random
        if N() < 0.12 and p.get("employment_income", 0) > 12000:
            p["employment_expenses"] = r.choice([2500, 2500.01, 2501, 3000, m(2000, 3500), m(100, 9000)])
        if N() < 0.12:
            p["property_income"] = r.choice([2500, 2501, m(1500, 4000), m(0, 40000)])
            if N() < 0.4:
                p["property_rental_income"] = round(p["property_income"] + r.choice([m(0, 3000), m(4000, 14000)]), 2)
        if N() < 0.1:
            p["savings_interest_income"] = r.choice([9999, 10000, m(2000, 10000), m(8000, 13000)])
        if N() < 0.1:
            p["dividend_income"] = r.choice([9999, 10000, m(2000, 10000), m(8000, 13000)])
        if N() < 0.05:
            p["miscellaneous_income"] = r.choice([2499, 2500, m(1000, 5000)])
        if N() < 0.05:
            p["capital_gains"] = r.choice([m(0, 20000), 3000, 3001])
        if N() < 0.05:
            p["sublet_income"] = r.choice([7500, 7501, m(2000, 12000)])
        if N() < 0.05:
            p["employer_pension_contributions"] = r.choice([m(20000, 90000), 60000, 65000])
        if r.random() < 0.05:
            p["company_car_benefit"] = m(500, 12000)
        if r.random() < 0.05:
            p["gift_aid"] = m(10, 4000)
        if r.random() < 0.05:
            p["care_hours"] = 40
        if r.random() < 0.15:
            p["student_loan_balance"] = r.choice([m(1, 3000), m(1000, 60000), 0])
        if r.random() < 0.08:
            p[FILES] = r.choice([True, False])
        return p

    for _ in range(n):
        kids = [{"age": r.randint(0, 15)} for _ in range(r.randint(0, 3))]
        kind = r.choice(["one", "couple", "grown", "two", "old"])
        units = {
            "one": lambda: [[adult(17, 65)] + kids],
            "couple": lambda: [[adult(20, 65), adult(20, 70)] + kids],
            "grown": lambda: [[adult(42, 65), adult(42, 65)], [adult(18, 28)], [adult(18, 28)]],
            "two": lambda: [[adult(20, 50), adult(20, 50)] + kids, [adult(20, 60), adult(20, 60)]],
            "old": lambda: [[adult(66, 90), adult(60, 90)]],
        }[kind]()
        homes.append((r.choice(REGIONS), units))
    for _, units in homes:
        for unit in units:
            for p in unit:
                flag = p.pop(FILES, None)
                if FLAGS and flag:
                    p[INPUT] = True
    return homes


def sweep(y):
    """One amount at a time over its range, on several levels of pay. One person a home."""
    extra = {"employment_expenses": [{"private_pension_income": 15000}, {"savings_interest_income": 5000}, {}], "employer_pension_contributions": [{"savings_interest_income": 5000}], "capital_gains": [{"private_pension_income": 10000}], "sublet_income": [{"dividend_income": 3000}]}
    points = {"employment_expenses": (500, 2499, 2500, 2501, 3000, 4500, 9000), "property_income": (500, 2000, 2001, 2500, 2501, 5000, 12000, 60000), "savings_interest_income": (1500, 2001, 6000, 9999, 10000, 25000, 60000), "dividend_income": (1500, 2001, 6000, 9999, 10000, 25000, 60000), "miscellaneous_income": (900, 2001, 2499, 2500, 9000, 40000), "private_pension_income": (3000, 12570, 30000, 100000), "capital_gains": (3000, 3001, 13000), "sublet_income": (4000, 7500, 7501, 12000), "employer_pension_contributions": (10000, 40000, 40001, 60000, 60001, 90000)}
    homes, k = [], 0
    for wage in (0, 14000, 24000, 28000, 40000, 62000, 98000, 104000, 160000):
        for name, amounts in points.items():
            for more in extra.get(name, [{}]):
                for amount in amounts:
                    k += 1
                    p = {"age": 68 if k % 4 == 0 else 40, "student_loan_plan": PLANS[(k + y) % 5], **more, name: amount}
                    if wage:
                        p["employment_income"] = wage
                    homes.append((REGIONS[k % 5], [[p]]))
    return homes


def situation(homes, y, skip=()):
    P, B, H, people = {}, {}, {}, []
    for i, (region, units) in enumerate(homes):
        everyone = []
        for j, unit in enumerate(units):
            names = []
            for k, p in enumerate(unit):
                name = f"p{i}_{j}_{k}"
                P[name] = {a: {y: b} for a, b in p.items() if a not in skip}
                names.append(name)
                people.append(p)
            B[f"b{i}_{j}"] = {"members": names}
            everyone += names
        H[f"h{i}"] = {"members": everyone, "region": {y: region}}
    return {"people": P, "benunits": B, "households": H}, people


def reasons(y, p, i, c, trade):
    """HMRC's published reasons, one bit each, in whole pence."""
    cent = lambda x: int(round(float(x) * 100))
    inp = lambda n: cent(p.get(n, 0))
    got = lambda n: cent(c[n][i])
    room = got("taxable_rent_a_room_income")
    rent = inp("property_income") + room - got("deductible_property_finance_costs")
    exempt = {2015: 11100, 2016: 11100, 2017: 11300, 2018: 11700, 2019: 12000, 2020: 12300, 2021: 12300, 2022: 12300, 2023: 6000}.get(y, 3000)
    cap = 10000000 if y <= 2022 else 15000000 if y == 2023 else 10**15
    tests = [
        bool(p.get(INPUT)), trade, rent > 250000 or room > 0 or inp("property_rental_income") > 1000000,
        inp("savings_interest_income") + inp("dividend_income") >= 1000000, inp("miscellaneous_income") >= 250000,
        inp("capital_gains") > exempt * 100, y <= 2023 and got("CB_HITC") > 0, got("total_income") > cap,
        y <= 2027 and inp("employment_expenses") > 250000,
        got("pension_annual_allowance_chargeable_amount") > 0,
    ]
    return sum(1 << n for n, t in enumerate(tests) if t)


def law(y, p, i, c, limits):
    """(repayment, interest income), in pence, from the inputs."""
    cent = lambda x: int(round(float(x) * 100))
    inp = lambda n: cent(p.get(n, 0))
    got = lambda n: cent(c[n][i])
    plan = p.get("student_loan_plan")
    if plan is None:
        return 0, 0, 0, 0, 0
    t = cent(threshold(plan, y, limits))
    rate = 6 if plan == "POSTGRADUATE" else 9
    wage = inp("employment_income") if y < 2029 else got("employment_income")
    stat = sum(inp(n) for n in ("statutory_sick_pay", "statutory_maternity_pay", "statutory_paternity_pay"))
    # The 2026 Act: sacrificed pay over £2,000 is Class 1 earnings from April 2029.
    extra = max(0, inp("pension_contributions_via_salary_sacrifice") - 200000) if y >= 2029 else 0
    class_1 = wage + stat + extra
    payroll = 12 * 100 * (rate * max(0, class_1 - t) // (100 * 12 * 100))
    # Trade: the £1,000 allowance exempts takings from 2017-18, or replaces costs.
    s = inp("self_employment_income")
    profit = max(0, s - inp("capital_allowances"))
    if s <= (0 if y < 2017 else 100000 if y < 2027 else 300000):
        profit = 0
    loss_used = got("trade_loss_relief_against_general_income")
    why = reasons(y, p, i, c, profit > 0 or loss_used > 0)
    files = why > 0
    car = inp("company_car_benefit")
    job = max(0, wage + stat + car - inp("payroll_giving") - inp("employment_expenses"))
    unearned = [got(n) for n in ("taxable_property_income", "taxable_savings_interest_income", "taxable_dividend_income", "taxable_miscellaneous_income")]
    unearned.append(max(0, inp("jsa_contrib_reported")) if y < 2099 else 0)
    U = sum(unearned)
    # Pensions, and the benefits that are neither unearned nor left out.
    others = inp("private_pension_income") + got("state_pension") + got("carers_allowance") + got("carer_support_payment") + got("scottish_carer_supplement") + got("widowed_parents_allowance")
    earnings = job + profit
    own, work = inp("personal_pension_contributions"), inp("employee_pension_contributions")
    relief = 0
    if p["age"] < 75:
        relief = min(own + work, max(earnings, min(360000, earnings + own)))
    income = job - min(job, car) + max(0, profit - inp("loss_relief")) + others
    total = max(0, income + (U if U > 200000 else 0) - loss_used - relief)
    back = rate * max(0, total - t) / 100
    due = max(payroll, back) if files else payroll
    if plan == "PLAN_5" and y < 2026:
        due = 0
    b = inp("student_loan_balance")
    if b > 0:
        due = min(due, b)
    return due, (total if files else class_1), why, payroll, back


def pack(a, kind="<i4"):
    return base64.b85encode(zlib.compress(np.asarray(np.rint(a), kind).tobytes(), 9)).decode()


@pytest.mark.parametrize("y", range(2015, 2031))
def test_draw(y):
    homes = draw(y) + sweep(y)
    probe = Simulation(situation={"people": {"a": {"age": {y: 30}}}, "benunits": {"b": {"members": ["a"]}}, "households": {"h": {"members": ["a"]}}})
    known = INPUT in probe.tax_benefit_system.variables
    S, people = situation(homes, y, () if known else (INPUT,))
    sim = Simulation(situation=S)
    get = lambda n, s=sim: np.asarray(s.calculate(n, y), float)
    names = "employment_income trade_loss_relief_against_general_income taxable_property_income taxable_savings_interest_income taxable_dividend_income taxable_miscellaneous_income state_pension carers_allowance carer_support_payment scottish_carer_supplement widowed_parents_allowance taxable_rent_a_room_income deductible_property_finance_costs CB_HITC total_income pension_annual_allowance_chargeable_amount".split()
    c = {n: get(n) for n in names}
    leaf = sim.tax_benefit_system.parameters(f"{y}-04-30").gov.hmrc.student_loans.thresholds
    limits = lambda plan, _: float(getattr(leaf, plan.lower()))
    L = [law(y, p, i, c, limits) for i, p in enumerate(people)]
    pay = get("student_loan_repayment")
    interest = get("plan_2_interest_rate")
    # The rate of someone with the lawful interest income as pay, and nothing else.
    twin = {"people": {f"q{i}": {"age": {y: 30}, "student_loan_plan": {y: "PLAN_2"}, "employment_income": {y: l[1] / 100}} for i, l in enumerate(L)}}
    twin["benunits"] = {f"b{i}": {"members": [f"q{i}"]} for i in range(len(L))}
    twin["households"] = {f"h{i}": {"members": [f"q{i}"]} for i in range(len(L))}
    lawful = get("plan_2_interest_rate", Simulation(situation=twin)) if y < 2029 else interest
    pytest.fail(f"\n@R {y} {len(homes)} {pack(pay * 100)} {pack([l[0] for l in L])} {pack(interest * 1e7)} {pack(lawful * 1e7)} {pack([l[2] for l in L])} {pack([l[3] for l in L])} {pack([l[4] for l in L])}", pytrace=False)
