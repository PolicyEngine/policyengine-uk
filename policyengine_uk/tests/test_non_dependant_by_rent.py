"""HB reg 74(5) and HB (SPC) reg 55(5), 15 April 2026."""

import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.tests.test_claimant_rent import YEAR, property_system, shared_home


@pytest.fixture(scope="module", autouse=True)
def release_property_system():
    yield
    property_system.cache_clear()


def home(rents, *, age=40, personal=False, lodging=0):
    people, families = {}, {}
    for i, rent in enumerate(rents):
        name = f"tenant{i}"
        people[name] = dict(
            age=age, is_household_head=i == 0, is_liable_for_household_rent=True
        )
        inputs = {}
        if rent is not None:
            if personal:
                people[name]["personal_rent"] = rent
            else:
                inputs["benunit_rent"] = rent
        families[name] = ([name], inputs)
    if lodging:
        people["tenant1"]["rent_paid_as_lodger"] = lodging
    people["sam"] = dict(age=30, is_liable_for_household_rent=False)
    families["sam"] = (["sam"], {})
    return shared_home(people, families)


def check_deductions(sim, expected):
    np.testing.assert_allclose(
        sim.calculate("housing_benefit_non_dep_deductions", YEAR),
        [*expected, 0],
        rtol=0,
        atol=0.005,
    )


def test_two_tenants_paying_3000_and_9000():
    sim = home([3000, 9000])
    np.testing.assert_allclose(
        sim.calculate("housing_benefit_eligible_rent", YEAR), [3000, 9000, 0]
    )
    # £20.40 per week times 1/4 and 3/4, for 52 weeks.
    check_deductions(sim, [265.20, 795.60])


@pytest.mark.parametrize(
    "rents, expected",
    [
        ([0, 12000], [0, 1060.80]),
        ([2000, 4000, 6000], [176.80, 353.60, 530.40]),
        ([12000], [1060.80]),
        ([None, None], [530.40, 530.40]),
        ([3000, None], [530.40, 530.40]),
        ([None, 12000], [530.40, 530.40]),
        ([3000, 8000], [530.40, 530.40]),
        # 2040p / 16 = 127.5p. Both halves round up each week.
        ([750, 11250], [66.56, 994.76]),
    ],
)
def test_family_totals(rents, expected):
    check_deductions(home(rents), expected)


def test_only_host_pays_lodging_but_no_direct_rent():
    sim = home([12000, 2000], age=75, lodging=2000)
    sim.set_input(
        "non_dependant_normally_resides_with",
        YEAR,
        ["EVERY_JOINT_OCCUPIER"] * 2 + ["OTHER_JOINT_OCCUPIERS"],
    )
    # Sam lives only with B. B keeps £2,000 less 52 weeks at £20.40.
    check_deductions(sim, [0, 1060.80])
    assert sim.calculate("housing_benefit", YEAR)[1] == pytest.approx(939.20)


def test_rents_supplied_after_construction():
    sim = home([None, 9000])
    sim.set_input("benunit_rent", YEAR, [3000, 9000, 0])
    np.testing.assert_allclose(
        sim.calculate("housing_benefit_eligible_rent", YEAR), [3000, 9000, 0]
    )
    check_deductions(sim, [265.20, 795.60])


def test_repeated_twelve_month_key_splits_by_rent(monkeypatch):
    monkeypatch.setattr(
        "policyengine_uk.tests.test_claimant_rent.YEAR", "month:2026-01:12"
    )
    # Equivalent annual periods preserve each family’s own rent.
    check_deductions(home([3000, 9000]), [265.20, 795.60])


def test_three_shared_non_dependants_and_one_paying_tenant():
    people = {
        "a": dict(age=75, is_household_head=True, is_liable_for_household_rent=True),
        "b": dict(age=75, is_household_head=False, is_liable_for_household_rent=True),
    }
    families = {
        "a": (["a"], dict(benunit_rent=12000)),
        "b": (["b"], dict(benunit_rent=0)),
    }
    for name in ("sam", "alex", "pat"):
        people[name] = dict(age=30, is_liable_for_household_rent=False)
        families[name] = ([name], {})
    sim = shared_home(people, families)
    # A bears all three charges of £20.40 a week for 52 weeks.
    check_deductions(sim, [3182.40, 0, 0, 0])
    assert sim.calculate("housing_benefit", YEAR)[0] == pytest.approx(8817.60)


def test_pension_age_tenants():
    check_deductions(home([3000, 9000], age=75), [265.20, 795.60])


def test_personal_payments():
    check_deductions(home([3000, 9000], personal=True), [265.20, 795.60])


def test_lodging_payment_is_separate():
    check_deductions(home([3000, 11000], lodging=2000), [265.20, 795.60])


def test_incomplete_personal_payments():
    check_deductions(home([3000, None], personal=True), [530.40, 530.40])


@pytest.mark.parametrize("key", ["month:2026-01:12", "year:2026"])
@pytest.mark.parametrize(
    "rents, expected",
    [
        ([2300, 9700], [203.32, 857.48]),
        ([6000, 6000], [530.40, 530.40]),
        ([2000, 4000, 6000], [176.80, 353.60, 530.40]),
    ],
)
def test_repeated_annual_rent_period(key, rents, expected):
    people, families = {}, {}
    for i, rent in enumerate([*rents, None]):
        name = str(i)
        people[name] = {
            "age": {YEAR: 75 if rent else 30},
            "is_household_head": {YEAR: i == 0},
            "is_liable_for_household_rent": {YEAR: rent is not None},
        }
        families[name] = {"members": [name]}
        if rent:
            families[name]["benunit_rent"] = {key if i < 2 else YEAR: rent}
    sim = Simulation(
        situation={
            "people": people,
            "benunits": families,
            "households": {
                "home": {
                    "members": list(people),
                    "rent": {YEAR: 12000},
                    "tenure_type": {YEAR: "RENT_FROM_COUNCIL"},
                }
            },
        }
    )
    check_deductions(sim, expected)
    assert sim.calculate("housing_benefit", YEAR)[:-1] == pytest.approx(
        [rent - charge for rent, charge in zip(rents, expected)], abs=0.01
    )


@pytest.mark.parametrize("key", ["month:2026-01:12", "year:2026"])
def test_repeated_rent_period_in_separate_homes(key):
    rents = {"a": 2300, "b": 9700}
    sim = Simulation(
        situation={
            "people": {name: {"age": {YEAR: 75}} for name in rents},
            "benunits": {
                name: {"members": [name], "benunit_rent": {key: rent}}
                for name, rent in rents.items()
            },
            "households": {
                name: {
                    "members": [name],
                    "rent": {YEAR: rent},
                    "tenure_type": {YEAR: "RENT_FROM_COUNCIL"},
                }
                for name, rent in rents.items()
            },
        }
    )
    assert sim.calculate("housing_benefit_eligible_rent", YEAR) == pytest.approx(
        [2300, 9700], abs=0.01
    )
