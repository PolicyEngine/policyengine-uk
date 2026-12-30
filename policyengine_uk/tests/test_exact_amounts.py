"""Check selected income and capital boundaries in whole pence under reforms.

``RULES`` works out total income and capital again in whole pence, from the
amounts entered, with nothing taken from the model. Couples are drawn whose
total comes to a limit or to a penny more. Each reform below abolishes some of
the variables the totals are made of, neutralizes others, gives others a new
formula or a new sum, limits others to the household head (``defined_for``), and
enters others.
"""

import random

import numpy as np
import pytest
from policyengine_core.parameters import Parameter, ParameterNode
from policyengine_core.periods import period
from policyengine_core.reforms import Reform

from policyengine_uk import Simulation
from policyengine_uk.entities import Household, Person
from policyengine_uk.model_api import YEAR as ANNUAL
from policyengine_uk.model_api import Variable
from policyengine_uk.utils.exact_amounts import (
    TAKEN_AS_STORED,
    WORKED_OUT,
    ExactAmounts,
)

YEAR = 2028
ELIGIBLE = "high_value_council_tax_surcharge_deferral_eligible"
INCOME_LIMIT = 3_500_000
CAPITAL_LIMIT = 1_600_000
TRADING_ALLOWANCE = 300_000
PROPERTY_ALLOWANCE = 100_000
RENT_A_ROOM_LIMIT = 750_000

# Two inputs of each entity that neither total reads. A reform's new formulas
# and sums use them.
SPARE = {
    "person": ("maintenance_expenses", "childcare_expenses"),
    "household": (
        "alcohol_and_tobacco_consumption",
        "clothing_and_footwear_consumption",
    ),
}


def trade_deduction(a):
    """The trading allowance on a profit, and what it leaves for other income."""
    profit, receipts = a("self_employment_income"), a("self_employment_gross_receipts")
    if receipts > 0 and receipts >= profit:
        relief = min(profit, TRADING_ALLOWANCE - (receipts - profit))
    else:
        relief = profit if profit <= TRADING_ALLOWANCE else 0
        receipts = min(max(profit, 0), TRADING_ALLOWANCE)
    return max(relief - a("capital_allowances"), 0), max(
        TRADING_ALLOWANCE - receipts, 0
    )


def property_deduction(a):
    profit, receipts = a("property_income"), a("property_rental_income")
    finance_costs = a("deductible_property_finance_costs")
    known = receipts > 0 and receipts >= profit
    if (receipts if known else profit) <= PROPERTY_ALLOWANCE:
        return max(profit - finance_costs, 0)
    expenses = a("property_allowable_expenses") + finance_costs
    relief = min(profit - finance_costs, PROPERTY_ALLOWANCE - expenses)
    return max(relief, 0) if known else 0


def property_expenses(a):
    profit, receipts = a("property_income"), a("property_rental_income")
    return receipts - profit if receipts > 0 and receipts >= profit else 0


def rent_a_room_limit(a):
    """The limit, halved where the other adult has receipts too."""
    receive = [adult("rent_a_room_receipts") > 0 for adult in (a, a.other)]
    return RENT_A_ROOM_LIMIT // 2 if all(receive) else RENT_A_ROOM_LIMIT


def add_up(*names):
    return lambda a: sum(a(name) for name in names)


def members_total(name):
    return lambda a: sum(member(name) for member in a.members)


def nearest(numerator, denominator):
    """A division of pence, to the nearest penny with halves up."""
    return (2 * numerator + denominator) // (2 * denominator)


INCOME_RULES = {
    "total_income": add_up("total_income_charged_to_tax"),
    "total_income_charged_to_tax": lambda a: (
        a("net_income_before_trade_loss_relief")
        + max(
            0,
            a("self_employment_income")
            - a("capital_allowances")
            - a("trading_allowance_deduction"),
        )
        - a("taxable_self_employment_income")
        - a("net_pay_pension_relief")
    ),
    "net_income_before_trade_loss_relief": add_up(
        "taxable_employment_income",
        "taxable_pension_income",
        "taxable_social_security_income",
        "taxable_self_employment_income",
        "taxable_property_income",
        "taxable_savings_interest_income",
        "taxable_dividend_income",
        "taxable_miscellaneous_income",
    ),
    "taxable_employment_income": lambda a: max(
        0,
        a("employment_income")
        + a("employment_benefits")
        + a("benefits_in_kind")
        - a("employment_deductions"),
    ),
    "employment_income": add_up(
        "employment_income_before_lsr",
        "employment_income_behavioral_response",
        "employer_ni_fixed_employer_cost_change",
        "salary_sacrifice_returned_to_income",
        "salary_sacrifice_broad_base_haircut",
    ),
    "employment_benefits": add_up(
        "statutory_sick_pay", "statutory_maternity_pay", "statutory_paternity_pay"
    ),
    "benefits_in_kind": add_up("company_car_benefit", "car_fuel_benefit"),
    "employment_deductions": add_up("employment_expenses", "payroll_giving"),
    "net_pay_pension_relief": lambda a: min(
        a("employee_pension_contributions"), a("taxable_employment_income")
    ),
    "employee_pension_contributions": add_up(
        "employee_pension_contributions_reported",
        "salary_sacrifice_returned_to_income",
    ),
    "taxable_pension_income": add_up("private_pension_income"),
    "taxable_social_security_income": add_up("social_security_income"),
    "social_security_income": add_up(
        "state_pension",
        "incapacity_benefit",
        "jsa_contrib",
        "esa_contrib_reported",
        "carers_allowance",
        "carer_support_payment",
        "scottish_carer_supplement",
        "widowed_parents_allowance",
    ),
    "state_pension": add_up(
        "basic_state_pension",
        "additional_state_pension",
        "new_state_pension",
        "state_pension_age_addition",
        "category_d_state_pension",
    ),
    "incapacity_benefit": add_up("incapacity_benefit_reported"),
    "jsa_contrib": add_up("jsa_contrib_reported"),
    "widowed_parents_allowance": add_up("widowed_parents_allowance_reported"),
    "taxable_self_employment_income": lambda a: max(
        0,
        a("self_employment_income")
        - a("loss_relief")
        - a("capital_allowances")
        - a("trading_allowance_deduction"),
    ),
    "trading_allowance_deduction": lambda a: trade_deduction(a)[0],
    "taxable_property_income": lambda a: (
        max(
            0,
            a("property_income")
            - a("deductible_property_finance_costs")
            - a("property_allowance_deduction"),
        )
        + a("taxable_rent_a_room_income")
    ),
    "property_allowance_deduction": add_up("property_allowance_deduction_if_used"),
    "property_allowance_deduction_if_used": property_deduction,
    "property_allowable_expenses": property_expenses,
    "taxable_rent_a_room_income": lambda a: (
        a("rent_a_room_receipts") - a("rent_a_room_relief")
    ),
    "rent_a_room_receipts": add_up("rent_from_boarders_and_lodgers", "sublet_income"),
    "rent_a_room_relief": lambda a: min(
        a("rent_a_room_receipts"), a("rent_a_room_limit")
    ),
    "rent_a_room_limit": rent_a_room_limit,
    "taxable_savings_interest_income": lambda a: max(
        0, a("savings_interest_income") + a("other_investment_income")
    ),
    "taxable_dividend_income": lambda a: max(
        0, a("dividend_income") - a("deficiency_relief")
    ),
    "taxable_miscellaneous_income": lambda a: (
        a("miscellaneous_income_before_trading_allowance")
        - a("miscellaneous_income_trading_allowance_deduction")
    ),
    "miscellaneous_income_before_trading_allowance": lambda a: max(
        0, a("miscellaneous_income")
    ),
    "miscellaneous_income_trading_allowance_deduction": lambda a: min(
        max(0, a("income_not_otherwise_charged")),
        max(0, a("miscellaneous_income")),
        trade_deduction(a)[1],
    ),
}


def share_parts(a):
    """Share-like capital without sale expenses, where the holdings are known."""
    holdings = [
        a(name)
        for name in (
            "directly_held_shares",
            "unit_and_investment_trusts",
            "stocks_and_shares_isa",
        )
    ]
    total = a("share_like_capital")
    return min(total, holdings[1] + holdings[2]) if sum(holdings) > 0 else 0


def share_total(a):
    aggregate = a("corporate_wealth")
    itemised = (
        a("directly_held_shares")
        + a("unit_and_investment_trusts")
        + a("stocks_and_shares_isa")
    )
    # An excess of a millionth or less is a rounding of the same holdings.
    exceeds = 1_000_000 * (itemised - aggregate) > max(aggregate, itemised)
    return itemised if exceeds else aggregate


CAPITAL_RULES = {
    "cash_isa": members_total("cash_isa_balance"),
    "stocks_and_shares_isa": members_total("stocks_and_shares_isa_balance"),
    "share_like_capital": share_total,
    "share_like_capital_with_sale_expenses": lambda a: (
        a("share_like_capital") - share_parts(a)
    ),
    "share_like_capital_without_sale_expenses": lambda a: (
        a("share_like_capital") - a("share_like_capital_with_sale_expenses")
    ),
}
FULL_VALUE = ["savings", "cash_isa", "share_like_capital_without_sale_expenses"]
LESS_SALE_EXPENSES = {
    "share_like_capital_with_sale_expenses": None,
    "owned_land": "owned_land_secured_debt",
    "other_residential_property_value": "other_residential_property_secured_debt",
    "non_residential_property_value": "non_residential_property_secured_debt",
    "overseas_property_value": None,
    "other_property_value": None,
}


def total_income(home):
    return sum(member("total_income") for member in home.members)


def capital(home):
    total = sum(max(0, home(name)) for name in FULL_VALUE)
    for member in home.members:
        name = "lifetime_isa_countable_capital"
        if member.calculates(name):
            total += nearest(3 * member("lifetime_isa_balance"), 4)
        else:
            total += member(name)
    for name, debt in LESS_SALE_EXPENSES.items():
        owed = home(debt) if debt else 0
        total += max(0, nearest(9 * max(0, home(name)) - 10 * owed, 10))
    return total


class Reference:
    """Amounts in whole pence: entered, as a reform makes them, or by a rule."""

    def __init__(self, amounts, changes, members=(), is_head=True):
        self.amounts = amounts
        self.changes = changes
        self.members = members
        self.is_head = is_head
        self.spare = SPARE["household" if members else "person"]

    def calculates(self, name):
        return name not in self.changes and name not in self.amounts

    def __call__(self, name):
        change = self.changes.get(name)
        if change in ("abolish", "neutralize"):
            return 0
        if name in self.amounts:
            return self.amounts[name]
        if change == "head only" and not self.is_head:
            return 0
        first, second = (self.amounts.get(spare, 0) for spare in self.spare)
        if change == "subtract":
            return first - second
        if change in ("two arguments", "three arguments"):
            return first + second
        rules = CAPITAL_RULES if self.members else INCOME_RULES
        return rules[name](self) if name in rules else 0


def replacement(name, change, entity):
    first, second = SPARE[entity.key]

    def two(population, period):
        return population(first, period) + population(second, period)

    def three(population, period, parameters):
        return population(first, period) + population(second, period)

    new = {
        "two arguments": {"formula": two},
        "three arguments": {"formula": three},
        "subtract": {"adds": [first], "subtracts": [second]},
    }[change]
    fixed = {"value_type": float, "entity": entity, "definition_period": ANNUAL}
    return type(name, (Variable,), {**fixed, "label": name, **new})


def reform(changes):
    class Change(Reform):
        def apply(self):
            for name, change in changes.items():
                if change == "neutralize":
                    self.neutralize_variable(name)
                elif change == "abolish":
                    gov = self.parameters.gov
                    if "abolitions" not in gov.children:
                        gov.add_child(
                            "abolitions", ParameterNode("gov.abolitions", data={})
                        )
                    gov.abolitions.add_child(
                        name,
                        Parameter(
                            f"gov.abolitions.{name}",
                            data={"values": {f"{YEAR}-01-01": True}},
                        ),
                    )
                elif change == "head only":
                    new = {"defined_for": "is_household_head"}
                    self.update_variable(type(name, (Variable,), new))
                else:
                    entity = self.get_variable(name).entity
                    entity = Person if entity.is_person else Household
                    self.replace_variable(replacement(name, change, entity))

    return Change


def meet(home, total, limit, levers):
    """Adjust one input to reach the target or fail the test."""
    for amounts, name in levers:
        if name not in amounts:
            continue
        before = amounts[name]
        amounts[name] = before + limit - total(home)
        if 0 <= amounts[name] <= 13_000_000 and total(home) == limit:
            return
        amounts[name] = before
    raise AssertionError(
        f"Expected {limit} pence, reached {total(home)} with {home.changes}"
    )


def check(draw, total, limit, changes, entered, seed, homes=100):
    """Compare the model's answer for ``homes`` couples with the reference."""
    rng = random.Random(seed)
    people, benunits, households, within = {}, {}, {}, []
    neutral = {name for name, change in changes.items() if change == "neutralize"}
    formula = {
        name
        for name, change in changes.items()
        if change in ("two arguments", "three arguments", "subtract")
    }
    for i in range(homes):
        home, adults, levers = draw(rng)
        for amounts, key in [(home, "household"), *((a, "person") for a in adults)]:
            first, second = SPARE[key]
            amounts[first] = rng.randint(100_000, 200_000)
            amounts[second] = rng.randint(0, 100_000)
            if formula:
                levers.append((amounts, first))
            known = HOUSEHOLD_NAMES if key == "household" else PERSON_NAMES
            for name in entered:
                if name in known:
                    amounts[name] = rng.randint(0, 300_000)
                    levers = [*levers, (amounts, name)]
            for name in formula:
                amounts.pop(name, None)
        members = [
            Reference(amounts, changes, is_head=j == 0)
            for j, amounts in enumerate(adults)
        ]
        members[0].other, members[1].other = members[1], members[0]
        reference = Reference(home, changes, members)
        meet(reference, total, limit + i % 2, levers)
        within.append(total(reference) <= limit)
        names = [f"a{i}", f"b{i}"]
        for j, (name, amounts) in enumerate(zip(names, adults)):
            people[name] = {
                "age": 50,
                "is_household_head": j == 0,
                "uses_property_allowance": True,
                **{k: v / 100 for k, v in amounts.items() if k not in neutral},
            }
        benunits[f"u{i}"] = {"members": names}
        households[f"h{i}"] = {
            "members": names,
            "region": "LONDON",
            "tenure_type": "OWNED_OUTRIGHT",
            "main_residence_value": 2_300_000,
            **{k: v / 100 for k, v in home.items() if k not in neutral},
        }
    groups = {"people": people, "benunits": benunits, "households": households}
    situation = {
        plural: {
            key: {
                name: value if name == "members" else {YEAR: value}
                for name, value in values.items()
            }
            for key, values in group.items()
        }
        for plural, group in groups.items()
    }
    simulation = Simulation(
        situation=situation, reform=reform(changes) if changes else None
    )
    np.testing.assert_array_equal(simulation.calculate(ELIGIBLE, YEAR), within)
    return simulation


def draw_income(rng):
    """A couple with savings over the limit and up to 31 income amounts each."""

    def some(most):
        return rng.randint(0, most) if rng.random() < 0.6 else 0

    adults = []
    for _ in range(2):
        adult = {name: some(60_000) for name in SMALL_INCOMES}
        profit, rent = some(400_000), some(200_000)
        adult |= {
            "employment_income_before_lsr": some(1_000_000),
            "self_employment_income": profit,
            "self_employment_gross_receipts": profit + some(400_000),
            "property_income": rent,
            "property_rental_income": rent + some(150_000),
            # Together more than the rent-a-room limit, for the head only.
            "rent_from_boarders_and_lodgers": 0 if adults else some(600_000),
            "sublet_income": 0 if adults else some(400_000),
            "employee_pension_contributions_reported": some(600_000),
            "salary_sacrifice_returned_to_income": some(800_000),
        }
        adults.append(adult)
    if rng.random() < 0.5:
        # High pay, most of it paid into a pension.
        adults[0]["employee_pension_contributions_reported"] = rng.randint(0, 6_000_000)
    levers = [
        (adults[0], name)
        for name in rng.sample(
            [
                "employment_income_before_lsr",
                "private_pension_income",
                "dividend_income",
                "basic_state_pension",
                "property_income",
                "self_employment_income",
            ],
            6,
        )
    ]
    levers.append((adults[1], "employment_income_before_lsr"))
    return {"savings": 10_000_000}, adults, levers


def draw_capital(rng):
    """A couple with income over the limit and up to 12 kinds of capital."""

    def some(most):
        return rng.randint(0, most) if rng.random() < 0.5 else 0

    home = {name: some(120_000) for name in CAPITAL_INPUTS}
    for name, debt in LESS_SALE_EXPENSES.items():
        if debt and home[name]:
            home[debt] = some(10_000_000)
            home[name] += nearest(10 * home[debt], 9)
    if rng.random() < 0.3:
        home["corporate_wealth"] = rng.randint(0, 900_000)
    adults = [
        {
            "employment_income": 5_000_000,
            "cash_isa_balance": some(100_000),
            "stocks_and_shares_isa_balance": some(100_000),
            "lifetime_isa_balance": some(200_000),
        }
        for _ in range(2)
    ]
    levers = [
        (home, "savings"),
        (adults[1], "cash_isa_balance"),
        (home, "directly_held_shares"),
        (home, "unit_and_investment_trusts"),
    ]
    rng.shuffle(levers)
    return home, adults, levers


SMALL_INCOMES = [
    "statutory_sick_pay",
    "statutory_maternity_pay",
    "statutory_paternity_pay",
    "employment_expenses",
    "payroll_giving",
    "private_pension_income",
    "savings_interest_income",
    "other_investment_income",
    "dividend_income",
    "deficiency_relief",
    "miscellaneous_income",
    "income_not_otherwise_charged",
    "capital_allowances",
    "loss_relief",
    "basic_state_pension",
    "additional_state_pension",
    "new_state_pension",
    "jsa_contrib_reported",
    "esa_contrib_reported",
    "incapacity_benefit_reported",
    "widowed_parents_allowance_reported",
    # Entered so that a carer support payment doesn't bring a supplement.
    "scottish_carer_supplement",
]
CAPITAL_INPUTS = [
    "savings",
    "directly_held_shares",
    "unit_and_investment_trusts",
    "corporate_wealth",
    *[name for name, debt in LESS_SALE_EXPENSES.items() if debt],
    "overseas_property_value",
    "other_property_value",
]
PERSON_CAPITAL = [
    "cash_isa_balance",
    "stocks_and_shares_isa_balance",
    "lifetime_isa_balance",
    "lifetime_isa_countable_capital",
]
TOP = [
    "total_income",
    "total_income_charged_to_tax",
    "net_income_before_trade_loss_relief",
]
# Every amount that total income is made of.
INCOME_NAMES = sorted(
    {
        *INCOME_RULES,
        *SMALL_INCOMES,
        "employment_income_before_lsr",
        "employment_income_behavioral_response",
        "employer_ni_fixed_employer_cost_change",
        "salary_sacrifice_broad_base_haircut",
        "salary_sacrifice_returned_to_income",
        "employee_pension_contributions_reported",
        "company_car_benefit",
        "car_fuel_benefit",
        "carers_allowance",
        "carer_support_payment",
        "category_d_state_pension",
        "state_pension_age_addition",
        "self_employment_income",
        "self_employment_gross_receipts",
        "property_income",
        "property_rental_income",
        "deductible_property_finance_costs",
        "rent_from_boarders_and_lodgers",
        "sublet_income",
    }
)
CAPITAL_NAMES = sorted(
    {
        *CAPITAL_RULES,
        *CAPITAL_INPUTS,
        *PERSON_CAPITAL,
        *(debt for debt in LESS_SALE_EXPENSES.values() if debt),
    }
)
PERSON_NAMES = {*INCOME_NAMES, *PERSON_CAPITAL}
HOUSEHOLD_NAMES = {*CAPITAL_NAMES} - PERSON_NAMES
# A simulation stores an entry for either of these under one of its parts.
STORED_AS_A_PART = {"employment_income", "employee_pension_contributions"}
CHANGES = ["abolish", "neutralize", "two arguments", "three arguments", "subtract"]


def deal(names, seed):
    """Changes for some of ``names`` and others to enter, at random."""
    rng = random.Random(seed)
    names = rng.sample(names, len(names))
    changes = {name: rng.choice(CHANGES) for name in names[:8]}
    return changes, [name for name in names[8:12] if name not in STORED_AS_A_PART]


def check_income(changes, entered=(), seed=0):
    return check(draw_income, total_income, INCOME_LIMIT, changes, entered, seed)


def check_capital(changes, entered=(), seed=0):
    return check(draw_capital, capital, CAPITAL_LIMIT, changes, entered, seed)


@pytest.mark.parametrize("seed", range(3))
def test_the_limits_hold_to_the_penny_at_current_law(seed):
    check_income({}, seed=seed)
    check_capital({}, seed=seed)


@pytest.mark.parametrize("seed", range(6))
def test_the_income_limit_holds_to_the_penny_under_reforms(seed):
    names = [name for name in INCOME_NAMES if name not in TOP]
    check_income(*deal(names, seed), seed=seed)


@pytest.mark.parametrize("seed", range(4))
def test_the_capital_limit_holds_to_the_penny_under_reforms(seed):
    names = [name for name in CAPITAL_NAMES if not name.endswith("_debt")]
    changes, entered = deal(names, seed)
    check_capital(dict(list(changes.items())[:5]), entered, seed=seed)


@pytest.mark.parametrize(
    "changes",
    [
        {"total_income": "two arguments"},
        {"total_income": "three arguments"},
        {"total_income_charged_to_tax": "subtract"},
        {"taxable_dividend_income": "abolish"},
        {"taxable_dividend_income": "neutralize"},
        {
            "taxable_employment_income": "head only",
            "employment_income": "head only",
            "social_security_income": "head only",
        },
    ],
    ids=str,
)
def test_a_reform_to_a_total_or_one_kind_of_income(changes):
    check_income(changes)


@pytest.mark.parametrize("name", ["cash_isa", "lifetime_isa_countable_capital"])
@pytest.mark.parametrize("change", ["abolish", "neutralize"])
def test_capital_that_a_reform_removes_does_not_count(name, change):
    check_capital({name: change})


def test_every_formula_behind_the_totals_is_listed(monkeypatch):
    """A formula that the totals read is worked out again, or is listed as one
    whose stored amount is used."""
    read = set()
    find = ExactAmounts._find

    def record(self, name):
        found = find(self, name)
        if found[0].dtype.kind == "f":
            read.add(name)
        return found

    monkeypatch.setattr(ExactAmounts, "_find", record)
    variables = check_income({}).tax_benefit_system.variables
    assert {"total_income", "employee_pension_contributions", "cash_isa"} <= read
    listed = WORKED_OUT | TAKEN_AS_STORED
    formulas = {
        name for name in read if variables[name].get_formula(period(YEAR)) is not None
    }
    assert formulas <= listed
    assert not WORKED_OUT & TAKEN_AS_STORED
    assert listed <= set(variables)
