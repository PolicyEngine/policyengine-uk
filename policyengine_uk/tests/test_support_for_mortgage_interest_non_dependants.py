"""Deductions for non-dependants from the Support for Mortgage Interest loan.

Reg. 14 of the Loans for Mortgage Interest Regulations 2017 asks for the
deduction that applies to the claimant. So it is worked out for the family that
owes the mortgage, whoever is the household head and in whatever order the
people are entered. The expected amounts are worked out here from the rules in
IS Regs Sch. 3 para. 18 and SPC Regs Sch. II para. 14 at 2026-27 rates.
"""

import random
from fractions import Fraction

import numpy as np
import pytest

from policyengine_uk import Simulation

YEAR = 2026
DEDUCTIONS = "support_for_mortgage_interest_non_dependant_deductions"
# Weekly income from which each weekly amount applies, for someone in work.
BANDS = [
    (0, 20_40),
    (192, 46_85),
    (279, 64_35),
    (365, 105_20),
    (485, 119_85),
    (605, 131_45),
]
HOMES = 60


# From here one stored number can stand for two whole numbers of pence, so the
# split between co-owners is known only to a penny a week for each deduction.
STORED_TO_THE_PENNY = 131_072_00


def member(rng, age):
    working = rng.random() < 0.5
    return {
        "age": age,
        "weekly_hours": rng.choice([16, 35]) if working else rng.choice([0, 15]),
        "employment_income": rng.randrange(1, 40) * 1_000 + 7,
        "private_pension_income": 0,
    }


def draw_home(rng, debts=(1, STORED_TO_THE_PENNY)):
    """Up to two families who owe a debt, and up to three who don't."""
    home = []
    for _ in range(rng.choice([1, 1, 1, 2])):
        # An adult son in the owner's own family is a non-dependant too.
        ages = [rng.randrange(40, 60), *([25] if rng.random() < 0.3 else [])]
        home.append(
            {
                "debt": rng.randrange(*debts),
                "couple": 1,
                "people": [member(rng, age) for age in ages],
                "blind": rng.random() < 0.15,
            }
        )
    for _ in range(rng.randrange(4)):
        couple = rng.choice([1, 2])
        home.append(
            {
                "debt": 0,
                "couple": couple,
                "people": [member(rng, rng.randrange(28, 90)) for _ in range(couple)],
                "lodger": rng.random() < 0.25,
            }
        )
    return home


def weekly_pence(people):
    """The higher amount for a couple, on their joint income."""
    income = Fraction(sum(person["employment_income"] for person in people), 52)
    amounts = [
        max(pence for edge, pence in BANDS if income >= edge)
        if person["weekly_hours"] >= 16
        else BANDS[0][1]
        for person in people
    ]
    return max(amounts)


def expected(home):
    """Each family's deductions for the year, in pence."""
    charged = []
    for family in home:
        others = family["people"][family["couple"] :]
        charged += [weekly_pence([person]) for person in others]
        if not family["debt"] and not family["lodger"]:
            charged.append(weekly_pence(family["people"][: family["couple"]]))
    total = sum(family["debt"] for family in home)
    return [
        0
        if not family["debt"] or family["blind"]
        else 52
        * sum(
            int(Fraction(amount * family["debt"], total) + Fraction(1, 2))
            for amount in charged
        )
        for family in home
    ]


def calculate(homes, head, reverse=False):
    """``head`` picks the entered household head's family from a home, or none."""
    people, benunits, households, names = {}, {}, {}, []
    for h, home in enumerate(homes):
        in_household = []
        chosen = head(home)
        for f, family in enumerate(home):
            members = []
            for i, inputs in enumerate(family["people"]):
                name = f"p{h}_{f}_{i}"
                claimant = i < family["couple"]
                people[name] = {
                    **{k: {YEAR: v} for k, v in inputs.items()},
                    "is_claimant_or_partner": {YEAR: claimant},
                    "is_blind": {YEAR: bool(i == 0 and family.get("blind"))},
                    "rent_paid_as_lodger": {
                        YEAR: 4_000 if i == 0 and family.get("lodger") else 0
                    },
                }
                if chosen is not None:
                    people[name]["is_household_head"] = {YEAR: f == chosen and i == 0}
                members.append(name)
            in_household += members
            benunits[f"b{h}_{f}"] = {
                "members": members,
                "support_for_mortgage_interest_loan_capital": {
                    YEAR: family["debt"] / 100
                },
                "universal_credit": {YEAR: 0},
                "child_benefit": {YEAR: 0},
                "pension_credit": {YEAR: 0},
            }
            names.append(f"b{h}_{f}")
        households[f"h{h}"] = {
            "members": in_household,
            "tenure_type": {YEAR: "OWNED_WITH_MORTGAGE"},
        }
    if reverse:
        people = dict(reversed(people.items()))
        benunits = dict(reversed(benunits.items()))
        households = dict(reversed(households.items()))
    simulation = Simulation(
        situation={"people": people, "benunits": benunits, "households": households}
    )
    amounts = np.rint(np.asarray(simulation.calculate(DEDUCTIONS, YEAR), float) * 100)
    by_name = dict(zip(benunits, amounts))
    return [by_name[name] for name in names]


@pytest.mark.parametrize(
    "head, reverse",
    [
        (lambda home: None, False),
        (lambda home: None, True),
        (lambda home: 0, False),
        (lambda home: len(home) - 1, False),
    ],
    ids=["none entered", "other order", "an owner", "the last family"],
)
def test_deductions_do_not_depend_on_the_household_head(head, reverse):
    rng = random.Random(14)
    homes = [draw_home(rng) for _ in range(HOMES)]
    amounts = [amount for home in homes for amount in expected(home)]
    assert calculate(homes, head, reverse) == amounts
    assert len({amount for amount in amounts}) > 20


def test_larger_debts_split_a_deduction_to_a_penny_a_week():
    rng = random.Random(18)
    homes = [draw_home(rng, (STORED_TO_THE_PENNY, 500_000_00)) for _ in range(HOMES)]
    # Two sisters and their nephew. 20.40 a week splits as 10.505000049 and
    # 9.894999951 by the debts entered, but the first is stored as 131,072.0625.
    sisters = [
        {
            "debt": debt,
            "couple": 1,
            "people": [{"age": 60, "weekly_hours": 0, "employment_income": 0}],
        }
        for debt in (131_072_07, 123_461_03)
    ]
    nephew = {
        "debt": 0,
        "couple": 1,
        "lodger": False,
        "people": [{"age": 40, "weekly_hours": 0, "employment_income": 0}],
    }
    for sister in sisters:
        sister["blind"] = False
    homes.append([*sisters, nephew])
    assert expected(homes[-1]) == [52 * 10_51, 52 * 9_89, 0]
    amounts = calculate(homes, lambda home: None)
    position = 0
    for home in homes:
        ours, exact = amounts[position : position + len(home)], expected(home)
        position += len(home)
        owners = [family for family in home if family["debt"]]
        # Everyone who can bring a deduction, at a penny a week each.
        most = 52 * sum(len(family["people"]) for family in home)
        for amount, right in zip(ours, exact):
            if len(owners) == 1:
                assert amount == right
            else:
                assert abs(amount - right) <= most
    assert abs(amounts[-3] - 52 * 10_51) <= 52
    assert abs(amounts[-2] - 52 * 9_89) <= 52
