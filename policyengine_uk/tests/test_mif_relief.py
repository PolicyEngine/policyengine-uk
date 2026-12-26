"""Coronavirus relief in the award and in Welsh Council Tax Reduction."""

import pytest

from policyengine_uk import Simulation

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")


def trader(year, region, age=30, children=()):
    people = {
        "trader": {
            "age": {year: age},
            "self_employment_income": {year: 4000},
            "hours_worked": {year: 1900},
            "employment_status": {year: "FT_SELF_EMPLOYED"},
        }
    }
    for i, child_age in enumerate(children):
        people[f"child{i}"] = {"age": {year: child_age}}
    return Simulation(
        situation={
            "people": people,
            "benunits": {
                "family": {"members": list(people), "would_claim_uc": {year: True}}
            },
            "households": {
                "home": {
                    "members": list(people),
                    "region": {year: region},
                    "rent": {year: 6000},
                    "council_tax": {year: 1500},
                }
            },
        }
    )


# 2021-22: £8.91 x 35 x 52 less basic rate tax and Classes 2 and 4.
GROSS = 8.91 * 35 * 52
FLOOR = GROSS - 0.2 * (GROSS - 12570) - 52 * 3.05 - 0.09 * (GROSS - 9568)
EARNINGS = (248 * FLOOR + 117 * 4000) / 365


@pytest.mark.parametrize(
    "year, age, children, expected",
    [
        (2019, 30, (), 1500),  # No UC even after relief. Legacy income below allowance.
        (2020, 30, (), 1204),
        (2020, 19, (), 1204),
        (2020, 30, (3, 6), 762.50),
        (2021, 30, (), 1500 - 0.2 * (1 - 0.63) * EARNINGS),
    ],
)
def test_welsh_reduction_uses_award_earnings(year, age, children, expected):
    # WSI 2013/3029 Sch 6 paras 3 and 9. Excess = earnings less UC taper.
    # Singles: £4000 - 63% x £4000. Parent: £4000 - 63% x (£4000 - 12 x £292).
    sim = trader(year, "WALES", age, children)
    assert sim.calculate("council_tax_benefit", year)[0] == pytest.approx(
        expected, abs=0.01
    )


@pytest.mark.parametrize("year, share", [(2019, 24 / 366), (2021, 117 / 365)])
def test_northern_ireland_partial_years(year, share):
    sim = trader(year, "NORTHERN_IRELAND")
    assert sim.calculate("uc_mif_suspended_share", year)[0] == pytest.approx(share)
    if year == 2021:
        # 12 x £324.84 + 6 x £86.67 + 12 x £232.82 less 63% of earnings.
        assert sim.calculate("universal_credit", year)[0] == pytest.approx(
            98.90, abs=0.01
        )
