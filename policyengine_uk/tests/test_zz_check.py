"""Throwaway: every home of one to three families against SI 2000/729 regs 2 and 3."""
from itertools import combinations_with_replacement as cwr
import pytest
from policyengine_uk.tests.test_pensioner_cost_of_living_payment import (
    PAYMENT, not_on_credit, on_credit, simulate)

UNITS = [((70,), 1), ((82,), 1), ((70, 70), 1), ((70, 82), 1), ((82, 82), 1),
         ((70,), 0), ((82,), 0), ((70, 70), 0), ((70, 82), 0), ((82, 82), 0)]
HOMES = [h for n in (1, 2, 3) for h in cwr(UNITS, n)]


def law(home, week):
    """(ordinary award, increase) for each person; week: units with the benefit in it."""
    people = []  # age, paid, full, couple has 80
    for i, (ages, credit) in enumerate(home):
        full = bool(credit) and week[i]
        for j, age in enumerate(ages):
            people.append([age, not (full and j == 1), full, max(ages) >= 80])
    out = []
    for i, (age, paid, full, c80) in enumerate(people):
        if not paid:
            out.append((0, 0)); continue
        others = [q for k, q in enumerate(people) if k != i and q[1]]
        if full or not others:
            out.append((300 if (c80 if full else age >= 80) else 200, 300))
        elif age < 80:
            out.append((100, 150))
        else:
            out.append((150 if any(q[0] >= 80 for q in others) else 200, 150))
    return out


def run(homes, entries, year):
    built = []
    for h, e in zip(homes, entries):
        e = iter(e) if e else None
        built.append([[{**(on_credit(a) if c else not_on_credit(a)),
                        **({"winter_fuel_payment": next(e)[0]} if e else {})} for a in ages]
                      for ages, c in h])
    return list(simulate(built, year).calculate(PAYMENT, year, map_to="household"))


@pytest.mark.parametrize("year", [2022, 2023])
def test_all(year):
    lines = []
    all_week = [law(h, [True] * len(h)) for h in HOMES]
    now = run(HOMES, [None] * len(HOMES), year)
    bad = [h for h, n, w in zip(HOMES, now, all_week) if n != sum(x[1] for x in w)]
    lines.append(f"{year}: {len(HOMES)} homes, nothing entered, benefit in the week: {len(bad)} off {bad[:5]}")
    for label, flag in [("nobody", lambda n: [False] * n), ("first family only", lambda n: [i == 0 for i in range(n)])]:
        due = [law(h, flag(len(h))) for h in HOMES]
        got = run(HOMES, due, year)
        bad = [(h, g, sum(x[1] for x in d)) for h, g, d in zip(HOMES, got, due) if g != sum(x[1] for x in d)]
        lines.append(f"{year}: benefit in the week for {label}, awards entered: {len(bad)} off {bad[:5]}")
        far = [(h, n, sum(x[1] for x in d)) for h, n, d in zip(HOMES, now, due)
               if abs(n - sum(x[1] for x in d)) > abs(300 - sum(x[1] for x in d))]
        lines.append(f"{year}: {label}, nothing entered, further than main's 300: {len(far)}")
        lines += [f"   {h} now {n:.0f} law {d}" for h, n, d in far]
    two = simulate([[[not_on_credit(70)], [not_on_credit(70)]]], 2024)
    lines.append(f"2024 England, two not on a benefit, winter_fuel_payment {list(two.calculate('winter_fuel_payment', 2024))}")
    pytest.fail("TABLE\n" + "\n".join(lines) + "\nEND")
