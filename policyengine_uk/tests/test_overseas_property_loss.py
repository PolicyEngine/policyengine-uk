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


@pytest.mark.parametrize(
    "total, overseas, receipts, year, expected",
    [
        (3333.3333, 3333.3333, 3333.3333, 2025, 2333.3333),
        (6066.6667, -600, 6666.6667, 2025, 5666.6667),
        # £10,000 uprated by 1.0400025390625, less one allowance.
        (10000, 10000, 10000, 2026, 9400.0254),
        (139000.02, -1000.05, 140000.07, 2025, 139000.0700),
        (5000, 2000, 4999.99, 2025, 3999.9900),
        (5000, 2000, 4999.95, 2025, 5000.0000),
    ],
)
def test_receipt_precision(total, overseas, receipts, year, expected):
    # ITTOIA ss.783BH–BI replace expenses with £1,000. Five pence
    # below profit is outside the rounding margin, so receipts are unknown.
    sim = landlord(
        2025,
        employment_income=30000,
        property_income=total,
        overseas_property_income=overseas,
        property_rental_income=receipts,
    )
    amount = float(sim.calculate("taxable_property_income", year)[0])
    if receipts == 140000.07:
        # Compare one month's share because annual float32 steps exceed 1p.
        assert amount / 12 == pytest.approx(expected / 12, abs=0.001)
    else:
        assert amount == pytest.approx(expected, abs=0.001)
    if receipts == 3333.3333:
        # (£30,000 + £2,333.3333 - £12,570) × 20%.
        assert sim.calculate("income_tax", year)[0] == pytest.approx(
            3952.6667, abs=0.001
        )


def test_receipts_beside_a_large_loss_abroad():
    # £1,236.73 of UK rent without expenses, less one allowance.
    sim = landlord(
        2025,
        employment_income=30000,
        property_income=-427265.14,
        overseas_property_income=-428501.87,
        property_rental_income=1236.73,
    )
    amount = sim.calculate("taxable_property_income", 2025)[0]
    assert amount == pytest.approx(236.73, abs=0.04)
    # (£30,000 + £236.73 - £12,570) x 20%.
    assert sim.calculate("income_tax", 2025)[0] == pytest.approx(3533.35, abs=0.01)


@pytest.mark.parametrize(
    "receipts, overseas, expected",
    [
        (6000, None, 7000.0000),
        (8000, None, 7000.0000),
        (6000, 0, 4000.0000),
        (8000, 0, 4000.0000),
        (6000, -2000, 5000.0000),
    ],
)
def test_fresh_total(receipts, overseas, expected):
    # A blank carries -£3,000. With an updated split, take the lower of
    # UK profit and known receipts less £1,000 (ITTOIA s.783BH).
    split = {2024: -3000}
    if overseas is not None:
        split[2025] = overseas
    sim = Simulation(
        situation={
            "people": {
                "owner": {
                    "age": {2025: 35},
                    "employment_income": {2025: 30000},
                    "property_income": {2024: 4000, 2025: 4000},
                    "overseas_property_income": split,
                    "property_rental_income": {2025: receipts},
                }
            },
            "households": {"home": {"members": ["owner"], "region": {2025: "LONDON"}}},
        }
    )
    assert sim.calculate("taxable_property_income", 2025)[0] == expected
    for name in ("property_income", "overseas_property_income"):
        guidance = sim.tax_benefit_system.get_variable(name).documentation
        assert "enter it again, including zero" in guidance


@pytest.mark.parametrize(
    "counted, total, overseas, due",
    [
        (4000, 10000, 6000, 2286),
        (0, 10000, 6000, 2286),
        # UK profit of £10,000 beside a £6,000 loss abroad. Tax is due on all of
        # the profit, and the £4,000 counted bears tax on £4,000.
        (4000, 4000, -6000, 2286),
    ],
)
def test_pensioner_counted_rent(counted, total, overseas, due):
    owner = {
        "age": 70,
        "private_pension_income": 14000,
        "property_income": total,
        "overseas_property_income": overseas,
    }
    if counted:
        owner.update(
            part_2_capital_value=20000,
            part_2_capital_income=counted,
            part_2_capital_income_source="PROPERTY_INCOME",
        )
    sim = Simulation(
        situation={
            "people": {"owner": {key: {2025: value} for key, value in owner.items()}},
            "benunits": {
                "family": {
                    "members": ["owner"],
                    "would_claim_pc": {2025: False},
                    "would_claim_uc": {2025: False},
                }
            },
            "households": {
                "home": {
                    "members": ["owner"],
                    "region": {2025: "LONDON"},
                    "tenure_type": {2025: "RENT_FROM_COUNCIL"},
                    "rent": {2025: 7800},
                }
            },
        }
    )
    # SI 2006/214 reg 33(12). The pension uses the personal allowance.
    # Tax on £1,430 plus either £4,000 or nothing is £1,086 or £286.
    tax = 1086.0000 if counted else 286.0000
    ctr_tax = "council_tax_reduction_income_tax_on_other_counted_income"
    assert sim.calculate("income_tax", 2025)[0] == due
    income = sim.calculate("housing_benefit_applicable_income", 2025)[0]
    assert income == 14000 + counted - tax
    assert sim.calculate(ctr_tax, 2025)[0] == tax


@pytest.mark.parametrize(
    "uk, loss, receipts, expected",
    [
        (1200, 500, 0, 1200.0000),
        (1000.01, 500, 0, 1000.0100),
        (1200, 500, 1200, 200.0000),
        (1200, 500, 3000, 1200.0000),
        (6000, 3000, 0, 6000.0000),
    ],
)
def test_unknown_expenses_and_unclaimed_losses(uk, loss, receipts, expected):
    # Missing receipts imply no extra allowance above £1,000. A claim
    # against general income under ITA s.120 has no separate input.
    sim = landlord(
        2025,
        property_income=uk - loss,
        overseas_property_income=-loss,
        property_rental_income=receipts,
    )
    assert sim.calculate("taxable_property_income", 2025)[0] == pytest.approx(
        expected, abs=0.001
    )


def test_scottish_finance_cost_assumption():
    # The single cost is assigned to the profitable UK letting.
    # (£14,900 - £12,570) × 19% - £900 × 20%.
    sim = Simulation(
        situation={
            "people": {
                "parent": {
                    "age": {2025: 44},
                    "employment_income": {2025: 14000},
                    "property_income": {2025: 0},
                    "overseas_property_income": {2025: -900},
                    "property_rental_income": {2025: 2400},
                    "property_finance_costs": {2025: 900},
                },
                "child": {"age": {2025: 6}},
            },
            "households": {
                "home": {"members": ["parent", "child"], "region": {2025: "SCOTLAND"}}
            },
        }
    )
    assert sim.calculate("income_tax", 2025)[0] == pytest.approx(262.7000, abs=0.001)
