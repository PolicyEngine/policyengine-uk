"""Separate UK and overseas property businesses (ITA 2007 s.118)."""

import numpy as np
import pytest

from policyengine_uk import Simulation

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")


def landlord(year, region="LONDON", **inputs):
    return Simulation(
        situation={
            "people": {
                "owner": {
                    key: {year: value} for key, value in {"age": 44, **inputs}.items()
                }
            },
            "households": {"home": {"members": ["owner"], "region": {year: region}}},
        }
    )


@pytest.mark.parametrize("overseas, tax", [(-1600, 3166), (0, 2846)])
def test_lodger(overseas, tax):
    # 20% of £26,000 - £12,570 + £9,900 - £7,500, less only a UK loss.
    sim = landlord(
        2025,
        employment_income=26000,
        sublet_income=9900,
        property_income=-1600,
        overseas_property_income=overseas,
    )
    assert sim.calculate("income_tax", 2025)[0] == pytest.approx(tax, abs=0.01)


@pytest.mark.parametrize("profit, files", [(2500, False), (2500.01, True)])
def test_rent_after_expenses(profit, files):
    # The £500 UK loss cannot reduce the overseas profit for Self Assessment.
    sim = landlord(
        2025,
        employment_income=40000,
        student_loan_plan="PLAN_2",
        property_income=profit - 500,
        overseas_property_income=profit,
    )
    assert sim.calculate("student_loan_repaid_through_tax_return", 2025)[0] == files


@pytest.mark.parametrize(
    "year, total, overseas, receipts, costs, expected",
    [
        (2025, 1500, 4000, 6000, 0, 4000),  # UK loss £2,500
        (2025, -3000, -1000, 0, 0, 0),
        (2025, 500, -1500, 0, 0, 2000),  # UK profit exceeds allowance
        (2025, 500, 800, 800, 0, 0),  # full relief
        (2025, 3500, 4000, 4000, 0, 3000),  # receipts less £1,000
        (2025, 6000, 3000, 6200, 0, 5200),  # one shared allowance
        (2025, 1000.07, 36.19, 1000.07, 0, 0.07),  # no expenses at all
        (2025, 1000.08, 36.19, 1000.08, 0, 0.08),
        (2025, 999.94, -0.07, 1000.01, 0, 0.01),
        (2025, 1000, 36.19, 1000, 0, 0),
        (2016, 6000, 2000, 0, 1500, 4500),
        (2016, 2000, 4000, 0, 500, 3500),
        (2016, 0, -0.01, 0, 0, 0.01),
        (2016, 0, 0, 0, 0, 0),
        (2016, 0, 0.01, 0, 0, 0.01),
    ],
)
def test_separate_profits(year, total, overseas, receipts, costs, expected):
    sim = landlord(
        year,
        "SCOTLAND",
        property_income=total,
        overseas_property_income=overseas,
        property_rental_income=receipts,
        property_finance_costs=costs,
    )
    amount = sim.calculate("taxable_property_income", year)[0]
    assert amount == pytest.approx(expected, abs=0.01)
    assert (amount > 0) == (expected > 0)


def test_receipts_without_expenses_get_the_whole_allowance():
    draw = np.random.default_rng(4021)
    people, homes, expected = {}, {}, []
    for i in range(150):
        uk, overseas = (int(x) for x in draw.integers(-60_000, 90_000, 2))
        gross = max(uk, 0) + max(overseas, 0)
        people[f"p{i}"] = {
            "age": {2025: 44},
            "property_income": {2025: (uk + overseas) / 100},
            "overseas_property_income": {2025: overseas / 100},
            "property_rental_income": {2025: gross / 100},
        }
        homes[f"h{i}"] = {"members": [f"p{i}"]}
        expected.append(max(gross - 100_000, 0) / 100 if overseas else np.nan)
    sim = Simulation(situation={"people": people, "households": homes})
    amount = np.where(
        np.isnan(expected), np.nan, sim.calculate("taxable_property_income", 2025)
    )
    np.testing.assert_allclose(amount, expected, rtol=0, atol=0.005)


@pytest.mark.parametrize("pay, files", [(98000, False), (98001, True)])
def test_total_for_tax_return(pay, files):
    # Pay plus £2,000 overseas profit reaches or exceeds £100,000 in 2022.
    sim = landlord(
        2022,
        employment_income=pay,
        student_loan_plan="PLAN_2",
        property_income=0,
        overseas_property_income=2000,
    )
    assert sim.calculate("student_loan_repaid_through_tax_return", 2022)[0] == files


@pytest.mark.parametrize("loss, tax", [(2500, 0), (2300, 20)])
def test_tax_on_room_only_includes_uk_profit(loss, tax):
    # £2,400 above the room limit leaves £0 or £100 at 20% in the UK.
    sim = landlord(
        2025,
        employment_income=26000,
        sublet_income=9900,
        property_income=5000 - loss,
        overseas_property_income=5000,
    )
    assert sim.calculate("rent_a_room_income_tax", 2025)[0] == pytest.approx(
        tax, abs=0.01
    )
