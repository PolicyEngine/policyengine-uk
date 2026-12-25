"""Made-up households: a table of amounts. Fails on purpose, to print it."""

import pytest

from policyengine_uk import Simulation

AWARDS = (
    "universal_credit",
    "housing_benefit",
    "child_tax_credit",
    "working_tax_credit",
    "income_support",
    "pension_credit",
)


def run(year, rows, outputs, reform=None, benunit=None, home=None):
    """rows: (label, [people inputs]) or (label, [people], benunit inputs)."""
    s = {"people": {}, "benunits": {}, "households": {}}
    for i, (_, people, *extra) in enumerate(rows):
        names = [f"h{i}p{j}" for j in range(len(people))]
        for n, p in zip(names, people):
            s["people"][n] = {k: {year: v} for k, v in p.items()}
        b = {**(benunit or {}), **(extra[0] if extra else {})}
        s["benunits"][f"b{i}"] = {
            "members": names,
            **{k: {year: v} for k, v in b.items()},
        }
        h = home or {"region": "LONDON"}
        s["households"][f"h{i}"] = {
            "members": names,
            **{k: {year: v} for k, v in h.items()},
        }
    sim = Simulation(situation=s, reform=reform)
    cols = [sim.calculate(o, year, map_to="household").tolist() for o in outputs]
    return [
        f"{year} {r[0]}: " + " ".join(f"{c[i]:.5f}" if abs(c[i]) < 1 else f"{c[i]:.2f}" for c in cols)
        for i, r in enumerate(rows)
    ]


def show(lines):
    # Pack the rows: the log keeps few lines.
    packed, line = [], ""
    for row in lines:
        if len(line) + len(row) > 380:
            packed.append(line)
            line = ""
        line += row + " ; "
    pytest.fail("\n" + "\n".join([*packed, line]), pytrace=False)


NI = ("ni_class_1_employee", "ni_class_4", "household_net_income")


def w(pay, dob, age, profit=0, male=True):
    return {
        "age": age,
        "date_of_birth": dob,
        "is_male": male,
        "employment_income": pay,
        "self_employment_income": profit,
    }


def test_ni():
    out = ["NI: class1 class4 net"]
    out += run(
        2025,
        [
            ("66 on 3 Oct, 12576", [w(12576, 19591003, 66)]),
            ("same, 30000", [w(30000, 19591003, 66)]),
            ("same, 12576 + profit 50270", [w(12576, 19591003, 66, 50270)]),
            ("same, 60000", [w(60000, 19591003, 66)]),
            ("66 on 9 Nov, 30000", [w(30000, 19591109, 65)]),
            ("66 on 9 Nov, 12576", [w(12576, 19591109, 65)]),
            ("aged 40, 12576", [w(12576, 19850607, 40)]),
            ("aged 40, 30000", [w(30000, 19850607, 40)]),
        ],
        NI,
    )
    kids = []
    for dob in (20061031, 20061115, 20061215, 20070115):
        for pay in (12276, 12576, 15000, 18000):
            kids.append(
                (f"mother, son b.{dob} {pay}", [w(0, 19770601, 45, 0, False), w(pay, dob, 15)])
            )
    out += run(2022, kids, NI)
    out += run(
        2022,
        [
            ("66 on 5 Oct, 12276", [w(12276, 19561005, 66)]),
            ("66 on 5 Oct, 12576", [w(12576, 19561005, 66)]),
            ("66 on 6 Dec, 100000", [w(100000, 19561206, 65)]),
            ("aged 45, 12276", [w(12276, 19770601, 45)]),
            ("aged 45, 12576", [w(12576, 19770601, 45)]),
            ("aged 45, 30000", [w(30000, 19770601, 45)]),
        ],
        NI,
    )
    out += run(2017, [("65 on 7 Nov, 8172", [w(8172, 19521107, 64)])], NI)
    out += run(
        2026,
        [
            (f"age 66 only, {p}", [{"age": 66, "employment_income": p}])
            for p in (12576, 30000)
        ],
        NI,
    )
    show(out)


LOAN = ("student_loan_repayment", "household_net_income")


def b(plan, pay=0, profit=0, savings=0, pension=0, contributions=0, age=38, **more):
    return [
        {
            "age": age,
            "student_loan_plan": plan,
            "employment_income": pay,
            "self_employment_income": profit,
            "savings_interest_income": savings,
            "private_pension_income": pension,
            "personal_pension_contributions": contributions,
            **more,
        }
    ]


PG = "POSTGRADUATE"


def test_repayment():
    rows = [
        ("PG profit 21000 savings 500", b(PG, 0, 21000, 500)),
        ("PG profit 21000 savings 2000", b(PG, 0, 21000, 2000)),
        ("PG profit 21000 savings 2001", b(PG, 0, 21000, 2001)),
        ("PG profit 21500 contributions 500", b(PG, 0, 21500, 0, 0, 500)),
        ("PG profit 51000 contributions 30000", b(PG, 0, 51000, 0, 0, 30000)),
        ("PG pay 21120", b(PG, 21120)),
        ("PG pay 21000 pension 500", b(PG, 21000, 0, 0, 500, age=58)),
        ("PG pay 21000 pension 20000", b(PG, 21000, 0, 0, 20000, age=58)),
        ("PG pay 21000 savings 5000", b(PG, 21000, 0, 5000)),
        ("PG pay 21600", b(PG, 21600)),
        ("PG pay 30000", b(PG, 30000)),
        ("P1 pay 28006", b("PLAN_1", 28006)),
        ("P1 pay 30000", b("PLAN_1", 30000)),
        ("P4 pay 40000", b("PLAN_4", 40000)),
        ("P5 pay 30000", b("PLAN_5", 30000)),
    ]
    out = ["LOAN: repayment net"] + run(2027, rows, LOAN)
    out += run(
        2028,
        [
            ("P4 profit 40000", b("PLAN_4", 0, 40000)),
            ("P1 profit 40000", b("PLAN_1", 0, 40000)),
        ],
        LOAN,
    )
    old = [
        ("P2 profit 30000 savings 2000", b("PLAN_2", 0, 30000, 2000)),
        ("P2 profit 35000 contributions 4000", b("PLAN_2", 0, 35000, 0, 0, 4000)),
        ("P2 pay 29500 pension 5000", b("PLAN_2", 29500, 0, 0, 5000, age=58)),
        ("P1 pay 30000", b("PLAN_1", 30000)),
        ("PG pay 21120", b(PG, 21120)),
        ("PG profit 51000 contributions 30000", b(PG, 0, 51000, 0, 0, 30000)),
    ]
    out += run(2025, old, LOAN) + run(2026, old, LOAN)
    show(out)


RATE = ("student_loan_interest_rate", "student_loan_repayment", "household_net_income")
UPPER = "gov.hmrc.student_loans.interest_rates.plan_2.upper_threshold"


def test_interest():
    out = ["RATE: rate repayment net"]
    P2 = "PLAN_2"
    out += run(
        2026,
        [
            ("pay 43480.70", b(P2, 43480.70)),
            ("pay 40000", b(P2, 40000)),
            ("pay 44268", b(P2, 44268)),
            ("pay 60000", b(P2, 60000)),
            ("pay 35000 pension 5000", b(P2, 35000, 0, 0, 5000)),
            ("profit 30000 savings 2000", b(P2, 0, 30000, 2000)),
            ("profit 35000 contributions 4000", b(P2, 0, 35000, 0, 0, 4000)),
            ("no income, student", b(P2, age=21, current_education="TERTIARY")),
        ],
        RATE,
    )
    out += run(
        2025,
        [
            ("no income, student", b(P2, age=21, current_education="TERTIARY")),
            ("pay 40000", b(P2, 40000)),
            ("pay 60000", b(P2, 60000)),
        ],
        RATE,
    )
    out += run(2016, [("pay 41000", b(P2, 41000)), ("pay 30000", b(P2, 30000))], RATE)
    out += run(2017, [("pay 41000", b(P2, 41000))], RATE)
    out += run(2018, [("pay 45000", b(P2, 45000))], RATE)
    out += run(2015, [("pay 60000", b(P2, 60000)), ("pay 20000", b(P2, 20000))], RATE)
    out += run(
        2024,
        [("pay 60000 balance 2500", b(P2, 60000, student_loan_balance=2500))],
        RATE,
    )
    show(out)


def test_interest_search():
    out = ["SEARCH: rate with the model's upper threshold, and with the law's"]
    for year, upper in ((2016, 41000), (2018, 45000), (2025, 51245), (2026, 52885)):
        low = {2016: 21000, 2018: 25000, 2025: 28470, 2026: 29385}[year]
        rows = [
            (f"{p:.0f}", b("PLAN_2", p))
            for p in [low + (upper - low) * k / 12 for k in range(13)]
        ]
        now = run(year, rows, RATE[:1])
        law = run(year, rows, RATE[:1], reform={UPPER: {str(year): upper}})
        out += [f"{n} | {m.split(': ')[1]}" for n, m in zip(now, law)]
    show(out)


FOODS = ("best_start_foods", "healthy_start_vouchers_in_income", "household_net_income")
PARENT = {"age": 29, "date_of_birth": 0, "healthy_start_vouchers": 0}


def f(label, *kids, vouchers=0, parent=None, **inputs):
    """kids: age, or (age, date of birth)"""
    people = [{**PARENT, "healthy_start_vouchers": vouchers, **(parent or {})}]
    for k in kids:
        age, dob = k if isinstance(k, tuple) else (k, 0)
        people.append({"age": age, "date_of_birth": dob, "healthy_start_vouchers": 0})
    return (label, people, inputs)


UC = {"universal_credit": 3000}
EARNED = "uc_earned_income_before_work_allowance"
CREDIT_INCOME = "tax_credits_current_year_income"


def foods(year, *rows):
    none = {**{a: 0 for a in AWARDS}, EARNED: 0, CREDIT_INCOME: 0}
    return run(year, rows, FOODS, benunit=none, home={"region": "SCOTLAND"})


def test_foods():
    out = ["FOODS: foods vouchers net"]
    out += foods(
        2019,
        f("UC baby b.9 Sep 2019, reports 255", (0, 20190909), vouchers=255, **UC),
        f("UC toddler", 1.5, **UC),
        f("UC baby", 0.5, **UC),
        f("UC toddler, reports 200.30", 1.5, vouchers=200.3, **UC),
        f("UC child b.13 Aug 2016, reports 55.80", (3, 20160813), vouchers=55.8, **UC),
        f("no award toddler, reports 120", 1.5, vouchers=120),
    )
    out += foods(
        2020,
        f("UC child b.14 Dec 2016, reports 153", (3, 20161214), vouchers=153, **UC),
        f("CTC child b.1 May 2017, income 16000", (3, 20170501), child_tax_credit=2500, **{CREDIT_INCOME: 16000}),
        f("CTC child b.1 May 2017, income 17000", (3, 20170501), child_tax_credit=2500, **{CREDIT_INCOME: 17000}),
        f("CTC toddler, income 16000", 1.5, child_tax_credit=2500, **{CREDIT_INCOME: 16000}),
        f("CTC+WTC child b.1 May 2017, income 8000", (3, 20170501), child_tax_credit=2800, working_tax_credit=200, **{CREDIT_INCOME: 8000}),
        f("UC earned 7800, child b.1 May 2017", (3, 20170501), **{**UC, EARNED: 7800}),
        f("UC earned 7800, baby + toddler, reports 663", 0.5, 1.5, vouchers=663, **{**UC, EARNED: 7800}),
        f("parent b.1 Sep 2002, baby, no award", 0.5, parent={"age": 18, "date_of_birth": 20020901}),
        f("parent 17, baby, no award", 0.5, parent={"age": 17}),
        f("UC baby + toddler", 0.5, 1.5, **UC),
        f("UC baby + toddler, reports 663", 0.5, 1.5, vouchers=663, **UC),
    )
    out += foods(
        2021,
        f("UC earned 7500, child b.28 Aug 2018, reports 18", (3, 20180828), vouchers=18, **{**UC, EARNED: 7500}),
        f("UC earned 7500, baby + toddler, reports 472.50", 0.5, 1.5, vouchers=472.5, **{**UC, EARNED: 7500}),
        f("UC earned 7500, baby + toddler", 0.5, 1.5, **{**UC, EARNED: 7500}),
        f("UC toddler", 1.5, **UC),
        f("UC 10 weeks pregnant from August", parent={"best_start_foods_pregnancy_paid_weeks": 10}, **UC),
    )
    out += foods(
        2023,
        f("UC earned 9000, child b.28 Mar 2021, reports 24.75", (2, 20210328), vouchers=24.75, **{**UC, EARNED: 9000}),
        f("UC earned 9000, baby + toddler", 0.5, 1.5, **{**UC, EARNED: 9000}),
        f("WTC toddler", 1.5, working_tax_credit=1000),
        f("parent 17, child b.28 Mar 2021", (2, 20210328), parent={"age": 17}),
        f("UC toddler", 1.5, **UC),
    )
    out += foods(
        2025,
        f("parent b.1 Sep 2007, baby, no award", 0.5, parent={"age": 18, "date_of_birth": 20070901}),
        f("UC baby + toddler, reports 842", 0.5, 1.5, vouchers=842, **UC),
        f("UC earned 9000, toddler", 1.5, **{**UC, EARNED: 9000}),
    )
    show(out)
