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



@pytest.mark.parametrize("skip", [True, False])
def test_part_two(skip):
    """Part 2 of the single homes, with and without its one home in which
    people write the same year in two ways."""
    r = random.Random(102)
    digests, note = {}, ""
    for turn in range(16):
        year = 2015 + (turn + 8) % 17
        h = home(r, year)
        for f in h[0]:
            for p in f:
                if turn % 5:
                    p.pop(SUB, None)
        which = list(REFORMS)[turn % 24 // 2 % 6] if turn % 2 else "none"
        if turn == 0 and not skip:
            v = values(build([h], REFORMS[which]), "net_income", year)
            note = f"{[p.get(SUB) for f in h[0] for p in f]} net income {v}"
            break
        if turn == 0:
            continue
        sim = build([h], REFORMS[which])
        for n in OUT:
            v = values(sim, n, year)
            digests.setdefault(n, hashlib.sha256()).update(
                v.encode() if isinstance(v, str) else v.tobytes()
            )
    pytest.fail(
        "PART2 " + note + " ".join(f"{n[:9]}={d.hexdigest()[:8]}" for n, d in digests.items()),
        pytrace=False,
    )
