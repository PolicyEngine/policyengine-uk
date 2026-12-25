"""Throwaway: a reader's tables for one pull request. Not for merging."""

import hashlib
import itertools
import random
import time
import warnings

import numpy as np
import pytest
from policyengine_core.reforms import Reform

from policyengine_uk import Simulation
from policyengine_uk.model_api import YEAR, Person, Variable

warnings.simplefilter("ignore")
SUB = "net_income_before_trade_loss_relief"
NATIONS = ["NORTH_EAST", "LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND"]
OUT = [
    "plan_2_interest_rate",
    "student_loan_repayment",
    "net_income",
    "adjusted_net_income",
    "income_tax",
    "household_net_income",
]


def build(homes, reform=None):
    s = {"people": {}, "benunits": {}, "households": {}}
    for h, (families, household) in enumerate(homes):
        everyone = []
        for f, people in enumerate(families):
            names = [f"p{h}_{f}_{i}" for i in range(len(people))]
            s["people"].update(zip(names, people))
            s["benunits"][f"b{h}_{f}"] = {"members": names}
            everyone += names
        s["households"][f"h{h}"] = {"members": everyone, **household}
    return Simulation(situation=s, reform=reform)


def values(sim, name, year):
    try:
        return np.asarray(sim.calculate(name, year))
    except Exception as e:
        return f"{type(e).__name__}"


def split(homes, sim, name, year):
    """The result cut into one piece for each home."""
    v = values(sim, name, year)
    if isinstance(v, str):
        return [v] * len(homes)
    if len(v) == len(homes) and sim.tax_benefit_system.variables[
        name
    ].entity.key == "household":
        return [v[i : i + 1] for i in range(len(homes))]
    sizes = [sum(map(len, fams)) for fams, _ in homes]
    return np.split(v, np.cumsum(sizes)[:-1])


def differs(a, b):
    if isinstance(a, str) or isinstance(b, str):
        return not (isinstance(a, str) and isinstance(b, str) and a == b)
    return not np.array_equal(a, b)


class doubled(Reform):
    def apply(self):
        class net_income_before_trade_loss_relief(Variable):
            value_type = float
            entity = Person
            label = "x"
            definition_period = YEAR

            def formula(person, period, parameters):
                return person("employment_income", period) * 2

        self.update_variable(net_income_before_trade_loss_relief)


class neutral(Reform):
    def apply(self):
        self.neutralize_variable(SUB)


class new_net(Reform):
    def apply(self):
        class net_income(Variable):
            value_type = float
            entity = Person
            label = "x"
            definition_period = YEAR

            def formula(person, period, parameters):
                return person(SUB, period) + 100

        self.update_variable(net_income)


CPS = "gov.contrib.cps.marriage_tax_reforms.expanded_ma."
REFORMS = {
    "none": None,
    "redefined subtotal": doubled,
    "neutral subtotal": neutral,
    "redefined net income": new_net,
    "allowance": {
        "gov.hmrc.income_tax.allowances.personal_allowance.amount": {
            "2015-01-01.2035-12-31": 15_000
        }
    },
    "plan 2 rate": {
        "gov.hmrc.student_loans.interest_rates.plan_2.additional_rate": {
            "2015-01-01.2035-12-31": 0.05
        }
    },
}


def money(r):
    return r.choice(
        [0, -500, 27_295, 28_470, 49_130, 51_245, 100_000, 12_570]
        + [round(r.uniform(5_000, 90_000), 2) for _ in range(10)]
    )


def person(r, year, entered):
    def y(v):
        return {year: v}

    p = {"age": y(r.randint(19, 72))}
    p["student_loan_plan"] = y(r.choice(["PLAN_2"] * 6 + ["PLAN_1", "PLAN_5", "NONE"]))
    if r.random() < 0.8:
        p["employment_income"] = y(max(0, money(r)))
    if r.random() < 0.3:
        p["self_employment_income"] = y(round(r.uniform(-9_000, 30_000), 2))
    for n, top in [
        ("private_pension_income", 9_000),
        ("savings_interest_income", 3_000),
        ("dividend_income", 3_000),
        ("property_income", 6_000),
        ("gift_aid", 900),
        ("payroll_giving", 500),
        ("benefits_in_kind", 4_000),
        ("employee_pension_contributions", 3_000),
    ]:
        if r.random() < 0.25:
            p[n] = y(round(r.uniform(0, top), 2))
    if r.random() < 0.12:
        p["trading_loss"] = y(round(r.uniform(0, 8_000), 2))
    for name in entered:
        kind = r.random()
        if kind < 0.7:
            p[name] = y(money(r))
        elif kind < 0.8:
            p[name] = {year - 1: money(r)}
        elif kind < 0.9:
            p[name] = {year - 1: money(r), year: money(r)}
        elif kind < 0.95:
            p[name] = {f"month:{year}-01:12": money(r)}
        else:
            p[name] = {f"year:{year}:2": money(r)}
    return p


ENTRIES = [
    [],
    [],
    [SUB],
    [SUB],
    ["net_income"],
    ["adjusted_net_income"],
    [SUB, "adjusted_net_income"],
    [SUB, "net_income"],
    ["trade_loss_relief_against_general_income"],
    [SUB, "trade_loss_relief_against_general_income"],
    ["taxable_employment_income"],
]


def home(r, year):
    entered = r.choice(ENTRIES)
    shape = r.choice([[1], [1], [2], [1, 1], [2, 1]])
    # The entry goes to one person only in some homes, to everyone in others.
    everyone = r.random() < 0.4
    chosen = r.randrange(sum(shape))
    families, count = [], 0
    for size in shape:
        family = []
        for _ in range(size):
            family.append(
                person(r, year, entered if everyone or count == chosen else [])
            )
            count += 1
        families.append(family)
    house = {"region": {year: r.choice(NATIONS)}}
    if r.random() < 0.5:
        house["rent"] = {year: r.randint(0, 12_000)}
    return families, house


@pytest.mark.parametrize("seed", range(8))
def test_drawn_mixes(seed):
    r = random.Random(seed)
    start = time.time()
    mixes = homes_seen = bad = 0
    lines, by_reform = [], {}
    names = list(REFORMS)
    for turn in range(60):
        if time.time() - start > 150:
            break
        year = r.randint(2015, 2031)
        which = names[(seed + turn // 4) % len(names)] if turn % 4 == 1 else "none"
        homes = [home(r, year) for _ in range(r.randint(3, 6))]
        reform = REFORMS[which]
        order = OUT[:]
        r.shuffle(order)
        together = build(homes, reform)
        got = {n: split(homes, together, n, year) for n in order}
        mixes += 1
        for i, h in enumerate(homes):
            alone = build([h], reform)
            homes_seen += 1
            wrong = [n for n in OUT if differs(split([h], alone, n, year)[0], got[n][i])]
            if wrong:
                bad += 1
                by_reform[which] = by_reform.get(which, 0) + 1
                if len(lines) < 2:
                    entered = sorted(
                        {k for f in h[0] for p in f for k in p if k in (
                            SUB, "net_income", "adjusted_net_income")}
                    )
                    n = wrong[0]
                    lines.append(
                        f"   {year} {which} home {i}/{len(homes)} entered {entered}: "
                        f"{wrong} {n}: alone {split([h], alone, n, year)[0]} beside {got[n][i]}"[:330]
                    )
    pytest.fail(
        f"DRAWN seed {seed}: {mixes} mixes, {homes_seen} homes, {bad} differ {by_reform} {time.time() - start:.0f} s\n"
        + "\n".join(lines),
        pytrace=False,
    )


@pytest.mark.parametrize("part", range(4))
def test_no_entered_subtotal(part):
    """The same rates on both commits, by a digest of the bytes."""
    r = random.Random(100 + part)
    digests, sample, count = {}, [], 0
    start = time.time()
    for turn in range(16):
        year = 2015 + (turn + 4 * part) % 17
        h = home(r, year)
        for f in h[0]:
            for p in f:
                if turn % 5:
                    p.pop(SUB, None)
        which = list(REFORMS)[turn % 24 // 2 % 6] if turn % 2 else "none"
        sim = build([h], REFORMS[which])
        count += 1
        for n in OUT:
            v = values(sim, n, year)
            digests.setdefault(n, hashlib.sha256()).update(
                v.encode() if isinstance(v, str) else v.tobytes()
            )
        if turn < 3:
            sample.append(f"{year} {np.asarray(values(sim, OUT[0], year)).tolist()}")
    pytest.fail(
        f"SINGLE part {part} {count} homes {time.time() - start:.0f} s: "
        + " ".join(f"{n[:12]}={d.hexdigest()[:10]}" for n, d in digests.items())
        + f" | {sample}"[:200],
        pytrace=False,
    )


def test_borrower_table():
    """The borrower of the branch's test beside every kind of neighbour."""
    rpi = {"gov.hmrc.student_loans.interest_rates.rpi_to_march": {"2024": 0.064}}
    base = {
        "age": 40, "student_loan_plan": "PLAN_2", "employment_income": 34_426.71,
        "private_pension_income": 1_592.10, "savings_interest_income": 1_172.67,
        "dividend_income": 1_021.01,
    }  # fmt: skip
    y = lambda p: {k: v if isinstance(v, dict) else {2024: v} for k, v in p.items()}
    borrower = ([[y(base)]], {})
    kinds = {
        "nothing": {},
        "subtotal": {SUB: 31_000},
        "net": {"net_income": 31_000},
        "ani": {"adjusted_net_income": 31_000},
        "sub+ani": {SUB: 45_000, "adjusted_net_income": 31_000},
        "sub+net": {SUB: 45_000, "net_income": 31_000},
        "sub 0": {SUB: 0},
        "sub -5": {SUB: -5},
        "sub 2023": {SUB: {2023: 31_000}},
        "sub two yrs": {SUB: {"year:2023:2": 31_000}},
    }
    neighbour = lambda k: ([[y({"age": 40, "student_loan_plan": "PLAN_2", **kinds[k]})]], {})
    rate = lambda *h: values(build(list(h), rpi), "plan_2_interest_rate", 2024).tolist()
    alone = {k: rate(neighbour(k))[0] for k in kinds}
    own = rate(borrower)[0]
    lines = [f"BORROWER alone {own:.8f}"]
    for k in kinds:
        a, b = rate(borrower, neighbour(k)), rate(neighbour(k), borrower)
        lines.append(
            f"  {k:12} neighbour alone {alone[k]:.8f}; beside {a[1]:.8f}/{b[0]:.8f}; "
            f"borrower {a[0]:.8f}/{b[1]:.8f} {'ok' if a == [own, alone[k]] == b[::-1] else 'DIFFERS'}"
        )
    wrong = total = 0
    for combo in itertools.permutations(kinds, 4):
        if hash(combo) and random.Random(str(combo)).random() > 0.004:
            continue
        got = rate(*map(neighbour, combo), borrower)
        total += 1
        wrong += got != [*(alone[k] for k in combo), own]
    lines.append(f"  five households, {total} orders: {wrong} differ")
    pytest.fail("\n".join(lines), pytrace=False)


def test_uk_totals():
    """Two investors who enter the UK total and their wealth in other years."""
    total, wealth = "uk_total_corporate_wealth", "corporate_wealth"
    food = "food_and_non_alcoholic_beverages_consumption"

    def investor(*years):
        return (
            [[{"age": {2025: 40}, "employment_income": {2025: 30_000}}]],
            {
                total: {y: 4e12 for y in years},
                wealth: {y: 200_000 for y in years},
                "uk_total_" + food: {y: 1e11 for y in years},
                food: {y: 4_000 for y in years},
            },
        )

    names = [total, "uk_total_" + food, wealth, "shareholding",
             "consumption_shareholding", "business_rates", "household_net_income"]  # fmt: skip
    lines = ["UK TOTALS"]
    for a, b, year in [
        ((2025,), (2026,), 2026), ((2025,), (2026,), 2027), ((2025,), (2025,), 2027),
        ((2024, 2025), (2026,), 2028), ((2025,), (), 2027),
    ]:  # fmt: skip
        homes = [investor(*a), investor(*b)]
        both, back = build(homes), build(homes[::-1])
        for i, h in enumerate(homes):
            alone = build([h])
            for n in names:
                one = float(values(alone, n, year)[0])
                two = float(values(both, n, year)[i])
                three = float(values(back, n, year)[1 - i])
                if one != two or one != three:
                    lines.append(
                        f"  A {a} B {b} in {year}: {'AB'[i]} {n[:34]} alone {one:.6g} beside {two:.6g}/{three:.6g}"
                    )
    pytest.fail("\n".join(lines[:40]), pytrace=False)
