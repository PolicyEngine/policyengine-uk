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


def test_more():
    from policyengine_uk.system import system

    out = ["MORE"]
    big = [
        ("P1 profit 100000 contributions 60000", b("PLAN_1", 0, 100000, 0, 0, 60000)),
        ("PG profit 100000 contributions 60000", b(PG, 0, 100000, 0, 0, 60000)),
        ("P1 pay 26000 pension 60000", b("PLAN_1", 26000, 0, 0, 60000, age=62)),
        ("P2 profit 28000 savings 2000", b("PLAN_2", 0, 28000, 2000)),
        ("P1 pay 40000 savings 9000", b("PLAN_1", 40000, 0, 9000)),
    ]
    for year in (2025, 2026, 2027):
        out += run(year, big, LOAN)
    out += run(
        2023,
        [
            ("mother, son b.20071031 12576", [w(0, 19780601, 45, 0, False), w(12576, 20071031, 15)]),
            ("mother, son b.20071031 30000", [w(0, 19780601, 45, 0, False), w(30000, 20071031, 15)]),
            ("mother, son b.20080115 30000", [w(0, 19780601, 45, 0, False), w(30000, 20080115, 15)]),
            ("mother, son b.20080115 14000", [w(0, 19780601, 45, 0, False), w(14000, 20080115, 15)]),
        ],
        NI,
    )
    out += run(
        2025,
        [
            ("mother, son b.20091031 12576", [w(0, 19800601, 45, 0, False), w(12576, 20091031, 15)]),
            ("66 on 30 Mar 2026, 12576", [w(12576, 19600330, 65)]),
            ("66 on 6 Oct, 50270 + profit 50270", [w(50270, 19591006, 66, 50270)]),
            ("aged 66 only, 30000", [{**w(30000, 0, 66)}]),
        ],
        NI,
    )
    t = system.parameters.gov.hmrc.student_loans.thresholds
    rpi = system.parameters.gov.economic_assumptions.yoy_growth.obr.rpi
    chain = {"plan_1": 28005, "plan_4": 35185, "plan_5": 26025}
    for y in range(2028, 2036):
        g = rpi(f"{y - 1}-01-01")
        row = [f"{y} rpi {g:.4f}"]
        for plan in chain:
            exact = round(chain[plan] * (1 + g), 4)
            chain[plan] = int(-(-exact // 5) * 5)
            row.append(f"{plan} {getattr(t, plan)(f'{y}-04-30'):.0f}/{chain[plan]}")
        out.append(" ".join(row))
    out += foods(
        2021,
        f("UC earned 7500, twins under 1 and toddler, reports 787.50", 0.5, 0.5, 1.5, vouchers=787.5, **{**UC, EARNED: 7500}),
        f("UC, child 3 moved over, all year, reports 229.75", (3, 20180407), vouchers=229.75, **UC),
    )
    out += foods(
        2020,
        f("UC, twins 3 moved over, b. 5 Mar 2017, reports 408", (3, 20170305), (3, 20170305), vouchers=408, **UC),
    )
    show(out)
