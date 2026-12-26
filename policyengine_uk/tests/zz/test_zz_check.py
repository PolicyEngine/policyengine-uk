"""Throwaway: made-up borrowers against the regulations, worked from the inputs."""

import collections
import random

import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.utils.single_precision import whole_pence

PLANS = ["PLAN_1", "PLAN_2", "PLAN_4", "PLAN_5", "POSTGRADUATE"]
UNEARNED = [
    "taxable_property_income",
    "taxable_savings_interest_income",
    "taxable_dividend_income",
    "taxable_miscellaneous_income",
    "jsa_contrib",
]
READ = UNEARNED + (
    "employment_income state_pension carers_allowance carer_support_payment "
    "scottish_carer_supplement incapacity_benefit esa_contrib_reported "
    "widowed_parents_allowance payroll_giving taxable_employment_income "
    "benefits_in_kind net_income student_loan_repayment"
).split()


def draw(seed, count):
    r = random.Random(seed)

    def m(a, b):
        return round(r.uniform(a, b), 2)

    def adult(lo, hi):
        p = {"age": r.randint(lo, hi), "student_loan_plan": r.choice(PLANS)}
        if r.random() < 0.75:
            p["employment_income"] = r.choice(
                [m(5_000, 28_000), m(24_000, 45_000), m(40_000, 130_000), 32_000]
            )
        x = r.random()
        if x < 0.35:
            p["self_employment_income"] = r.choice(
                [m(1, 999), 1_000, 1_000.01, m(1_001, 5_000), m(5_000, 70_000)]
            )
        elif x < 0.42:
            p["trading_loss"] = m(500, 15_000)
        if p["age"] > 57 and r.random() < 0.6:
            p["private_pension_income"] = m(1_000, 40_000)
        if p["age"] >= 67:
            p["state_pension_reported"] = m(4_000, 11_500)
        for name in ("savings_interest_income", "dividend_income", "property_income"):
            if r.random() < 0.2:
                p[name] = r.choice([m(1, 1_999), 1_000, 2_000, 2_000.01, m(2_001, 40_000)])
        if r.random() < 0.3:
            p["employee_pension_contributions"] = m(300, 9_000)
        if r.random() < 0.3:
            p["personal_pension_contributions"] = m(300, 15_000)
        if r.random() < 0.1:
            p["pension_contributions_via_salary_sacrifice"] = m(500, 9_000)
        if r.random() < 0.08:
            p["employment_expenses"] = m(50, 3_000)
        if r.random() < 0.05:
            p["statutory_maternity_pay"] = m(500, 7_000)
        if r.random() < 0.05:
            p["company_car_benefit"] = m(500, 8_000)
        if r.random() < 0.05:
            p["payroll_giving"] = m(20, 900)
        if r.random() < 0.05:
            p["jsa_contrib_reported"] = m(100, 3_000)
        if r.random() < 0.05:
            p["esa_contrib_reported"] = m(100, 5_000)
        if r.random() < 0.15:
            p["student_loan_balance"] = m(100, 9_000)
        return p

    homes = []
    for _ in range(count):
        kind = r.choice(["one", "couple", "grown child", "two families", "pensioners"])
        kids = [{"age": r.randint(0, 15)} for _ in range(r.randint(0, 2))]
        units = {
            "one": [[adult(20, 66)] + kids],
            "couple": [[adult(20, 64), adult(20, 64)] + kids],
            "grown child": [[adult(45, 64), adult(45, 64)], [adult(19, 27)]],
            "two families": [[adult(22, 50), adult(22, 50)] + kids, [adult(22, 60)]],
            "pensioners": [[adult(66, 84), adult(60, 84)]],
        }[kind]
        region = r.choice(["SCOTLAND", "WALES", "NORTHERN_IRELAND", "LONDON"])
        homes.append((region, units))
    return homes


def simulate(homes, y):
    people, units, houses, order = {}, {}, {}, []
    for h, (region, families) in enumerate(homes):
        inside = []
        for f, family in enumerate(families):
            names = []
            for i, person in enumerate(family):
                name = f"p{h}_{f}_{i}"
                people[name] = {k: {str(y): v} for k, v in person.items()}
                names.append(name)
                order.append(person)
            units[f"b{h}_{f}"] = {"members": names}
            inside += names
        houses[f"h{h}"] = {"members": inside, "region": {str(y): region}}
    s = Simulation(situation={"people": people, "benunits": units, "households": houses})
    return s, order


def by_law(y, p, c, threshold):
    """(payroll deductions, regulation 29(4) amount or None) in pence."""
    plan = p["student_loan_plan"]
    if plan == "PLAN_5" and y < 2026:
        return 0, None
    rate = 6 if plan == "POSTGRADUATE" else 9
    limit = round(threshold * 100)

    def of(name):
        return round(100 * p.get(name, 0))

    wages = round(100 * float(c["employment_income"]))
    class_1 = wages + of("statutory_maternity_pay")
    if y >= 2029:
        class_1 += max(0, of("pension_contributions_via_salary_sacrifice") - 200_000)
    payroll = 1_200 * (rate * max(0, class_1 - limit) // 120_000)
    allowance = 100_000 if y >= 2017 else 0
    profit = of("self_employment_income")
    profit = profit if profit > (300_000 if y >= 2027 else allowance) else 0
    car = of("company_car_benefit")
    job = wages + of("statutory_maternity_pay") - of("payroll_giving")
    job = max(0, job + car - of("employment_expenses"))
    rent = of("property_income")
    rent = rent if rent > allowance else 0
    unearned = rent + of("savings_interest_income") + of("dividend_income")
    unearned += of("jsa_contrib_reported")
    benefits = sum(
        round(100 * float(c[name]))
        for name in (
            "state_pension",
            "carers_allowance",
            "carer_support_payment",
            "scottish_carer_supplement",
        )
    )
    everything = job + profit + unearned + benefits + of("private_pension_income")
    everything += of("esa_contrib_reported")
    loss = min(of("trading_loss"), everything)
    if not profit and not loss:
        return payroll, None
    ras, net_pay = (
        of("personal_pension_contributions"),
        of("employee_pension_contributions"),
    )
    earnings = job + profit
    room = earnings + min(max(0, 360_000 - earnings), ras)
    relief = min(ras + net_pay, room) if p["age"] < 75 else 0
    total = job - min(job, car) + profit + benefits + of("private_pension_income")
    total += unearned if unearned > 200_000 else 0
    total -= loss + relief
    return payroll, rate * max(0, total - limit) / 100


def before(s, y, threshold, rate):
    """The formula of a93728b7e1 on this simulation's incomes."""

    def of(name):
        return np.asarray(s.calculate(name, y), dtype=float)

    gift = of("payroll_giving")
    car = np.minimum(of("taxable_employment_income") + gift, of("benefits_in_kind"))
    pence = sum(whole_pence(of(n)) for n in UNEARNED)
    left = np.where(pence > 200_000, 0, sum(of(n) for n in UNEARNED))
    left = left + of("incapacity_benefit") + of("esa_contrib_reported")
    income = np.maximum(of("net_income") + gift - car - left, 0)
    return rate * np.maximum(0, income - threshold)


@pytest.mark.parametrize("seed", [11, 12, 13, 14])
def test_drawn_homes(seed):
    homes = draw(seed, 170)
    n, worst, shown = collections.Counter(), {}, []
    for y in range(2015, 2031):
        s, order = simulate(homes, y)
        c = {name: np.asarray(s.calculate(name, y), dtype=float) for name in READ}
        p = s.tax_benefit_system.parameters.gov.hmrc.student_loans.thresholds
        t = {q: float(p.children[q.lower()](f"{y}-04-30")) for q in PLANS}
        plan = [x.get("student_loan_plan") for x in order]
        limit = np.array([t.get(q, np.inf) for q in plan])
        rate = np.array([0.06 if q == "POSTGRADUATE" else 0.09 for q in plan])
        old = before(s, y, limit, rate)
        for i, x in enumerate(order):
            if not plan[i]:
                assert c["student_loan_repayment"][i] == 0
                continue
            row = {name: c[name][i] for name in READ}
            payroll, regulation_29 = by_law(y, x, row, limit[i])
            files = regulation_29 is not None
            one = regulation_29 if files else payroll
            two = max(one, payroll)
            balance = round(100 * x.get("student_loan_balance", 0)) or np.inf
            one, two = min(one, balance) / 100, min(two, balance) / 100
            was = 0 if plan[i] == "PLAN_5" and y < 2026 else min(old[i], balance / 100)
            new = c["student_loan_repayment"][i]
            n["borrower-years"] += 1
            n["taken to file"] += files
            if abs(new - one) > 0.03:
                n["not reg 29 or payroll"] += 1
                if len(shown) < 4:
                    shown.append((y, round(new, 2), round(one, 2), x))
            n["before: not reg 29 or payroll"] += abs(was - one) > 0.03
            n["filers with pay"] += files and row["employment_income"] > 0
            n["filers whose payroll took more"] += files and payroll > regulation_29
            n["before: not the larger"] += abs(was - two) > 0.03
            if abs(new - two) > 0.03:
                n["not the larger of the two"] += 1
                gap = abs(new - two) - abs(was - two)
                if gap > 0.03:
                    n["further than before from the larger"] += 1
                    n[f"further, profit {'over' if x.get('self_employment_income') else 'nil'}"] += 1
                    n["further: with pay"] += "employment_income" in x
                    n["further: pension relief"] += any("pension_contributions" in k and "sacrifice" not in k for k in x)
                    n["further by over 100"] += gap > 100
                    if gap > worst.get("gap", 0):
                        worst = dict(gap=round(gap, 2), year=y, now=round(new, 2), was=round(was, 2), larger=two, person=x)
    pytest.fail(f"\nSEED {seed} {dict(n)}\n WORST {worst}\n SHOWN {shown}", pytrace=False)


def test_print_households():
    def show(y, people, region="LONDON"):
        s, _ = simulate([(region, [[{"age": 38, **p}]]) for p in people], y)
        return np.round(s.calculate("student_loan_repayment", y).astype(float), 2).tolist()

    pay, gain, ras, net = (
        "employment_income",
        "self_employment_income",
        "personal_pension_contributions",
        "employee_pension_contributions",
    )
    two, five = {"student_loan_plan": "PLAN_2"}, {"student_loan_plan": "PLAN_5"}
    one = {"student_loan_plan": "PLAN_1"}
    out = [
        "ISSUE 2025 " + str(show(2025, [
            {**two, gain: 35_000, ras: 4_000},
            {**one, gain: 100_000, ras: 60_000},
            {**one, pay: 40_000, "savings_interest_income": 9_000},
            {**one, pay: 26_000, "private_pension_income": 60_000},
        ])),
        "ISSUE 2027 " + str(show(2027, [
            {**one, pay: 30_000}, {"student_loan_plan": "POSTGRADUATE", pay: 21_120}])),
        "BOTH 2025 plan 2 " + str(show(2025, [
            {**two, pay: 40_000, net: 4_000},
            {**two, pay: 40_000, net: 4_000, gain: 1_000},
            {**two, pay: 40_000, net: 4_000, gain: 1_500},
            {**two, pay: 40_000, gain: 1_500},
            {**two, pay: 60_000, ras: 20_000},
            {**two, pay: 60_000, ras: 20_000, gain: 1_500},
            {**two, pay: 40_000, "trading_loss": 10_000},
            {**two, pay: 40_000, "employment_expenses": 3_000, gain: 1_500},
        ])),
        "BODY 2026 " + str(show(2026, [
            {**five, pay: 20_000, gain: 20_000, ras: 4_000},
            {**five, pay: 30_000, "employment_expenses": 3_000},
            {**five, gain: 30_000, "jsa_contrib_reported": -500},
            {**five, gain: 30_000, "jsa_contrib_reported": -500, "dividend_income": 2_100},
            {**five, gain: 30_000, "esa_contrib_reported": -500},
            {**five, gain: 30_000, "incapacity_benefit": -500},
            {**five, gain: 30_000, "jsa_contrib_reported": -500, "esa_contrib_reported": 800},
            {**five, gain: -4_000, pay: 40_000},
            {**five, gain: -4_000, "private_pension_income": 60_000},
            {**five, pay: 25_133.33}, {**five, pay: 25_133.34},
        ])),
        "BODY 2026 Scotland " + str(show(2026, [
            {**five, gain: 30_000, "jsa_contrib_reported": -500},
            {**five, gain: 30_000, "jsa_contrib_reported": -500, "dividend_income": 2_100}], "SCOTLAND")),
 "ISSUE NEAR 2026 " + str(show(2026, [
            {**two, pay: 35_000, net: 1_750, gain: 1_500},
            {**two, pay: 35_000, net: 1_750},
            {**two, pay: 35_000, ras: 3_500, gain: 1_500},
            {**two, pay: 35_000, gain: 1_500, "payroll_giving": 2_000},
            {**two, pay: 35_000, gain: 1_500, "loss_relief": 1_500, net: 1_750},
        ])),
        "BODY 2029 " + str(show(2029, [
            {**two, pay: 30_000, "pension_contributions_via_salary_sacrifice": 6_000}])),
        "RENT 2025 " + str(show(2025, [{**two, pay: 20_000, "property_income": 60_000}])),
    ]
    pytest.fail("\n" + "\n".join(out), pytrace=False)
