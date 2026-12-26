"""Shared Housing Benefit deductions for a £12,000 council tenancy in 2026."""

import pytest

from policyengine_uk import Simulation
from policyengine_uk.tests.test_claimant_rent import YEAR, property_system, shared_home
from policyengine_uk.tests.test_non_dependant_by_rent import check_deductions


@pytest.fixture(scope="module", autouse=True)
def release_property_system():
    yield
    property_system.cache_clear()


def tenancy(first, second):
    people = {
        name: dict(
            age=75 if name != "sam" else 30,
            is_household_head=name == "a",
            is_claimant_or_partner=True,
            is_liable_for_household_rent=name != "sam",
        )
        for name in ("a", "b", "sam")
    }
    families = {
        "a": (["a"], dict(benunit_rent=first)),
        "b": (["b"], dict(benunit_rent=second)),
        "sam": (["sam"], {}),
    }
    return people, families


@pytest.mark.parametrize("reverse", [False, True])
def test_equivalent_rent_periods(reverse):
    people, families = tenancy(2300, 9700)
    periods = ["2026", "month:2026-01:12"]
    if reverse:
        periods.reverse()
    sim = Simulation(
        situation={
            "people": {
                name: {key: {YEAR: value} for key, value in inputs.items()}
                for name, inputs in people.items()
            },
            "benunits": {
                "a": {"members": ["a"], "benunit_rent": {periods[0]: 2300}},
                "b": {"members": ["b"], "benunit_rent": {periods[1]: 9700}},
                "sam": {"members": families["sam"][0]},
            },
            "households": {
                "home": {
                    "members": list(people),
                    "rent": {YEAR: 12000},
                    "tenure_type": {YEAR: "RENT_FROM_COUNCIL"},
                }
            },
        }
    )
    # 2,040p × 23/120 = 391p and 2,040p × 97/120 = 1,649p a week.
    check_deductions(sim, [203.32, 857.48])


@pytest.mark.parametrize("direct", [0, 100])
def test_commercial_lodger_has_one_other_tenant(direct):
    people, families = tenancy(12000 - direct, 2000 + direct)
    people["b"]["rent_paid_as_lodger"] = 2000
    people["sam"].update(
        rent_paid_as_lodger=2000, householder_rent_agreement_type="COMMERCIAL"
    )
    sim = shared_home(people, families)
    # Preserve the sole other tenant's whole £20.40 weekly deduction.
    check_deductions(sim, [0, 1060.80])
    assert sim.calculate("housing_benefit", YEAR)[1] == pytest.approx(939.20 + direct)


@pytest.mark.parametrize("restricted", [False, True])
def test_three_adults_residence(restricted):
    people, families = tenancy(11900, 100)
    for name in ("sam", "alex", "pat"):
        people[name] = people["sam"].copy()
        families[name] = ([name], {})
        if restricted:
            families[name][1]["non_dependant_normally_resides_with"] = (
                "OTHER_JOINT_OCCUPIERS"
            )
    # Three weekly charges of £20.23 and £0.17, or £20.40 for B alone.
    expected = [0, 3182.40] if restricted else [3155.88, 26.52]
    check_deductions(shared_home(people, families), [*expected, 0, 0])


@pytest.mark.parametrize("personal", [False, True])
def test_two_liable_adults_in_one_family(personal):
    people, families = tenancy(11900, 100)
    people["c"] = dict(
        age=30, is_liable_for_household_rent=True, is_claimant_or_partner=False
    )
    families["a"][0].append("c")
    if personal:
        for name, rent in zip("abc", (4000, 100, 7900)):
            people[name]["personal_rent"] = rent
    # A owes £4,000 if specified, otherwise half of £11,900.
    # £20.40 × 4/12 = £6.80 or £20.40 × 5950/12000 = £10.115 weekly.
    check_deductions(
        shared_home(people, families), [353.60 if personal else 526.24, 8.84]
    )


@pytest.mark.parametrize(
    "couple, liable, direct, lodger_direct, deductions, awards",
    [
        (True, True, 0, 0, [1060.80], [939.20]),
        (True, False, 0, 0, [1060.80], [939.20]),
        (False, True, 0, 0, [530.40, 530.40], [1469.60, 1469.60]),
        (False, True, 100, 0, [1060.80, 0], [1039.20, 2000]),
        (False, True, 0, 100, [0, 0], [2000, 2000]),
    ],
)
def test_commercial_lodger_and_joint_tenants(
    couple, liable, direct, lodger_direct, deductions, awards
):
    people, families = tenancy(12000 - direct - lodger_direct, 2000 + direct)
    people["b"]["rent_paid_as_lodger"] = 2000
    people["c"] = dict(people["b"], is_liable_for_household_rent=liable)
    if couple:
        families["b"][0].append("c")
        people["c"]["rent_paid_as_lodger"] = 0
    else:
        families["c"] = (["c"], dict(benunit_rent=2000))
    people["sam"].update(
        rent_paid_as_lodger=2000,
        householder_rent_agreement_type="COMMERCIAL",
        is_liable_for_household_rent=bool(lodger_direct),
    )
    if lodger_direct:
        families["sam"][1]["benunit_rent"] = 2000 + lodger_direct
    families["sam"] = families.pop("sam")
    sim = shared_home(people, families)
    # Share £20.40 a week equally only when neither tenant pays direct rent.
    check_deductions(sim, [0, *deductions])
    assert sim.calculate("housing_benefit", YEAR)[1:-1] == pytest.approx(
        awards, abs=0.01
    )
