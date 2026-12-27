"""Annual UC for a 40-year-old working 35 hours a week, with no housing costs."""

import pytest

from policyengine_uk import Simulation


def household(year, *, employee=False, startup=False, partner=False, region="LONDON"):
    income = "employment_income" if employee else "self_employment_income"
    people = {
        "worker": {
            "age": {year: 40},
            "hours_worked": {year: 35 * 52},
            income: {year: 2_000},
            "uc_is_in_startup_period": {year: startup},
        }
    }
    if partner:
        people["partner"] = {"age": {year: 40}, "employment_income": {year: 3_000}}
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
                    "tenure_type": {year: "OWNED_OUTRIGHT"},
                }
            },
        }
    )


def test_self_employed_with_low_profit_2020():
    sim = household(2020)
    # SI 2020/371 regs 2 and 3. No work allowance or tax on £2,000.
    assert sim.calculate("universal_credit", 2020)[0] == pytest.approx(
        12 * 409.89 - 0.63 * 2_000, abs=0.01
    )
    assert sim.calculate("uc_earned_income", 2020)[0] == 2_000


@pytest.mark.parametrize("year", [2019, 2022])
def test_full_floor_outside_suspension(year):
    sim = household(year)
    assert sim.calculate("uc_mif_applies", year)[0]
    assert sim.calculate("universal_credit", year)[0] == 0


@pytest.mark.parametrize("region", ["LONDON", "NORTHERN_IRELAND"])
def test_four_periods_without_floor_in_2021(region):
    sim = household(2021, region=region)
    # April to July include the uplift. The floor exhausts UC from August.
    assert sim.calculate("universal_credit", 2021)[0] == pytest.approx(
        4 * (324.84 + 86.67 - 0.63 * 2_000 / 12), abs=0.01
    )
    gross = 8.91 * 35 * 52
    floor = gross - (gross - 12_570) * 0.20 - 52 * 3.05 - (gross - 9_568) * 0.09
    assert sim.calculate("uc_earned_income", 2021)[0] == pytest.approx(
        (4 * 2_000 + 8 * floor) / 12, abs=0.01
    )


@pytest.mark.parametrize("facts", [{"employee": True}, {"startup": True}])
@pytest.mark.parametrize(
    "year, allowance", [(2020, 12 * 409.89), (2021, 12 * 324.84 + 6 * 86.67)]
)
def test_no_floor_for_employee_or_startup(year, allowance, facts):
    sim = household(year, **facts)
    assert not sim.calculate("uc_mif_applies", year)[0]
    assert sim.calculate("universal_credit", year)[0] == pytest.approx(
        allowance - 0.63 * 2_000, abs=0.01
    )


@pytest.mark.parametrize(
    "year, months, monthly", [(2020, 12, 594.04), (2021, 4, 509.91 + 86.67)]
)
def test_couple_counts_both_actual_earnings_during_suspension(year, months, monthly):
    sim = household(year, partner=True)
    assert sim.calculate("universal_credit", year)[0] == pytest.approx(
        months * (monthly - 0.63 * (2_000 + 3_000) / 12), abs=0.01
    )
