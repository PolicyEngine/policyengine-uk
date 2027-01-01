"""Northern Ireland rating-year examples for 2025–26 and historical tax."""

from itertools import product

import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.tests.test_domestic_rates_reliefs_properties import (
    on_universal_credit,
)
from policyengine_uk.variables.gov.gov_tax import GOV_TAX_VARIABLES


@pytest.mark.parametrize("explicit", [False, True])
@pytest.mark.parametrize("pay, charge", [(30_000, 1774.14), (47_410, 2400)])
def test_parent_flags_and_partner_roles(explicit, pay, charge):
    flags = list(product([False, True], repeat=2))
    inputs = on_universal_credit(
        2025, [dict(ages=[35, 55, 10], earnings=pay, bill=2400)] * len(flags)
    )
    for i, parents in enumerate(flags):
        for j, parent in enumerate(parents):
            person = inputs["people"][f"p{i}_{j}"]
            person["is_parent"] = {2025: parent}
            if explicit:
                person["is_claimant_or_partner"] = {2025: True}
    # The younger parent flag identifies the partner. The elder's alone
    # leaves an adult unresolved, so preserve the gross bill.
    expected = [charge if explicit or younger else 2400 for younger, _ in flags]
    actual = Simulation(situation=inputs).calculate("domestic_rates_payable", 2025)
    assert actual == pytest.approx(expected, abs=0.01)


def test_two_months_of_pay():
    # £6,000 annually less £4,104, times 15%. At assessment use
    # (£3,000 - £342 - 55% of £2,316) times 12 times 15% instead.
    family = dict(
        ages=[35, 12, 10, 8], bill=3650, uc_earned_income_before_work_allowance=6000
    )
    inputs = on_universal_credit(2025, [family, family])
    inputs["benunits"]["b1"]["rate_relief_assessed_excess"] = {2025: 1384.20}
    actual = Simulation(situation=inputs).calculate("domestic_rates_payable", 2025)
    assert actual == pytest.approx([284.40, 2491.56], abs=0.01)


def test_october_birthdays():
    # £2 a day for 182, 177 and 176 days. Age alone assumes a full year.
    inputs = on_universal_credit(
        2025, [dict(ages=[age], bill=3650) for age in (70, 70, 69, 70)]
    )
    for i, date in enumerate([19551001, 19551006, 19551007]):
        inputs["people"][f"p{i}_0"]["date_of_birth"] = {2025: date}
    actual = Simulation(situation=inputs).calculate("domestic_rates_payable", 2025)
    assert actual == pytest.approx([3286, 3296, 3298, 2920], abs=0.01)


@pytest.mark.parametrize("year", [1999, 2000, 2007])
def test_only_domestic_rates_in_tax(year):
    simulation = Simulation(situation=on_universal_credit(year, [dict(ages=[35])]))
    for name in GOV_TAX_VARIABLES:
        if name != "domestic_rates_payable":
            simulation.set_input(name, year, np.array([0.0]))
    assert simulation.calculate("gov_tax", year)[0] == pytest.approx(1200, abs=0.01)


def test_pensioner_tax_includes_tv_licence():
    inputs = on_universal_credit(2025, [dict(ages=[75], earnings=30_000)])
    simulation = Simulation(situation=inputs)
    # Income tax £3,486, rates £960 and licence £174.50. Winter fuel adds £200.
    assert simulation.calculate("household_tax", 2025)[0] == pytest.approx(
        4620.50, abs=0.01
    )
    assert simulation.calculate("household_net_income", 2025)[0] == pytest.approx(
        25579.50, abs=0.01
    )


@pytest.mark.parametrize("partner", [False, True])
@pytest.mark.parametrize(
    "age, education, bill",
    [
        (17, "UPPER_SECONDARY", 0),
        (18, "UPPER_SECONDARY", 0),
        # Somebody of 25 can be a partner, so the charge stands.
        (25, "NOT_IN_EDUCATION", 1_200),
    ],
)
def test_a_child_still_at_school_is_not_an_unclear_adult(partner, age, education, bill):
    # Nobody earns, so income is not above the Universal Credit maximum and the
    # relief covers the whole £1,200 (SR 2017/184 regulation 10(3)(a)).
    year = 2026
    people = {
        "parent": {"age": {year: 45}},
        "child": {"age": {year: age}, "current_education": {year: education}},
    }
    family = {"would_claim_uc": {year: True}}
    if partner:
        people["partner"] = {"age": {year: 45}}
        family["is_married"] = {year: True}
    sim = Simulation(
        situation={
            "people": people,
            "benunits": {"family": {"members": list(people), **family}},
            "households": {
                "home": {
                    "members": list(people),
                    "region": {year: "NORTHERN_IRELAND"},
                    "domestic_rates": {year: 1_200},
                }
            },
        }
    )
    assert sim.calculate("domestic_rates_less_reliefs", year)[0] == bill


def test_an_assessment_counts_for_its_own_year_only():
    # 15% of 12 x £315 is £567 in 2026-27. Without earnings the next year has no
    # excess, unless somebody enters one.
    sim = Simulation(
        situation={
            "people": {"parent": {"age": {2026: 45}}, "child": {"age": {2026: 8}}},
            "benunits": {
                "family": {
                    "members": ["parent", "child"],
                    "would_claim_uc": {2026: True},
                    "rate_relief_assessed_excess": {2026: 315},
                }
            },
            "households": {
                "home": {
                    "members": ["parent", "child"],
                    "region": {2026: "NORTHERN_IRELAND"},
                    "domestic_rates": {2026: 1_200, 2027: 1_200},
                }
            },
        }
    )
    left = [
        sim.calculate("domestic_rates_less_reliefs", year)[0] for year in (2026, 2027)
    ]
    assert left == pytest.approx([567, 0], abs=0.01)
