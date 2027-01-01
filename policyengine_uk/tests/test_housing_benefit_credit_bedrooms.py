"""SI 2006/213 B13, regs 70–71 and Schedule 4 paragraph 10A."""

import pytest

from policyengine_uk import Simulation

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")


def award(pay, hours=2.38375, rent=8000, bedrooms=2, pension=5200, **entries):
    person = dict(
        age=35,
        employment_income=pay,
        weekly_hours=hours,
        private_pension_income=pension,
        receives_limited_capability_for_work_credits=True,
        housing_benefit_reported=4000,
    )
    family = dict(
        would_claim_uc=False,
        housing_benefit_claimant_has_limited_capability_for_work=True,
        housing_benefit_applicable_amount=4706,
        **entries,
    )
    home = dict(
        country="ENGLAND",
        tenure_type="RENT_FROM_COUNCIL",
        num_bedrooms=bedrooms,
        rent=rent,
    )

    def dated(values):
        return {key: {2024: value} for key, value in values.items()}

    simulation = Simulation(
        situation={
            "people": {"worker": dated(person)},
            "benunits": {"family": {"members": ["worker"], **dated(family)}},
            "households": {"home": {"members": ["worker"], **dated(home)}},
        }
    )
    return simulation.calculate("housing_benefit", 2024)[0]


@pytest.mark.parametrize("weekly", [5.01, 19.99, 20, 20.01, 25, 30, 35, 38.14, 100])
def test_credits_only_spare_room(weekly):
    # £8,000 × 86% − 65% × (£5,200 − £4,706).
    assert award(weekly * 52) == pytest.approx(6558.9000, abs=0.001)


@pytest.mark.parametrize("pay", [1939.99, 1940, 1940.01])
def test_zero_assessment_with_credits(pay):
    # £7,800 × 86% − £321.10. An explicit default still allows calculation.
    result = award(pay, 2, 7800, housing_benefit_permitted_work_disregard=0)
    assert result == pytest.approx(6386.9000, abs=0.001)


@pytest.mark.parametrize("bedrooms, expected", [(1, 7678.9000), (3, 5678.9000)])
def test_no_or_two_spare_rooms(bedrooms, expected):
    # 100% or 75% of £8,000, less £321.10.
    assert award(1983.28, bedrooms=bedrooms) == pytest.approx(expected, abs=0.001)


@pytest.mark.parametrize(
    "weekly, expected",
    [(183.49, 6880.0000), (183.50, 6880.0000), (183.51, 5025.2620)],
)
def test_higher_limit(weekly, expected):
    # No pension or tax. Above the limit the existing safeguard retains
    # £8,000 less 65% × (£9,542.52 − £260 − £4,706).
    assert award(weekly * 52, 15.99, pension=0) == pytest.approx(expected, abs=0.001)


@pytest.mark.parametrize(
    "weekly, hours, expected",
    [
        # At or below £5 the applied and special amounts are equal.
        (4.99, 2, 7678.9000),
        (5, 2, 7678.9000),
        (100, 15.99, 6558.9000),
        # At 16 hours only the £20 route remains. Without replacement
        # the safeguard retains £8,000 less 65% × (£10,140 − £4,706).
        (100, 16, 4467.9000),
        (100, 16.01, 4467.9000),
    ],
)
def test_replacement_must_exceed_standard(weekly, hours, expected):
    assert award(weekly * 52, hours) == pytest.approx(expected, abs=0.001)
