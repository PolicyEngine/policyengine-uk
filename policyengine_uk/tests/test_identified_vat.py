from datetime import date, timedelta

import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.system import system
from policyengine_uk.utils.vat import hospitality_periods


@pytest.mark.parametrize(
    "change,before,after",
    [
        ("2020-07-15", 0.20, 0.05),
        ("2021-10-01", 0.05, 0.125),
        ("2022-04-01", 0.125, 0.20),
        ("2026-06-25", 0.20, 0.05),
        ("2026-09-02", 0.05, 0.20),
    ],
)
def test_temporary_rates(change, before, after):
    for tree in (system.parameters, system.parameters.baseline):
        vat = tree.gov.hmrc.vat
        schedule = vat.hospitality
        for offset in (-1, 0, 1):
            day = (date.fromisoformat(change) + timedelta(days=offset)).isoformat()
            rate = (
                vat.reduced_rate(day)
                if schedule.reduced(day)
                else schedule.intermediate_rate(day) or vat.standard_rate(day)
            )
            assert rate == pytest.approx(before if offset < 0 else after)


@pytest.mark.parametrize(
    "year,counts",
    [(2020, (100, 265, 0)), (2021, (5, 178, 182)), (2026, (296, 69, 0))],
)
def test_fiscal_days(year, counts):
    schedule = system.parameters.gov.hmrc.vat.hospitality
    assert hospitality_periods(schedule, year)[:3] == counts


def spending(**inputs):
    return Simulation(
        situation={
            "people": {"adult": {"age": {2021: 42}}},
            "households": {
                "home": {
                    "members": ["adult"],
                    "restaurants_and_hotels_consumption": {2021: 1200},
                    **{name: {2021: value} for name, value in inputs.items()},
                }
            },
        }
    )


@pytest.mark.parametrize("amount", [0, 0.01, 1199.99, 1200, 1200.01])
@pytest.mark.parametrize("share", [0.5, 1])
def test_meals_capped_at_parent(amount, share):
    sim = spending(
        qualifying_hospitality_spending=amount, full_rate_vat_expenditure_rate=share
    )
    known = min(amount, 1200)
    expected = (1200 - known) * share * 0.2 / 0.483 + known * 32.65 / 365
    if share == 1 and known > 0:
        # At most the unnamed balance can also bear 20% (VATA 1994 s2).
        expected = (1200 - known) * 0.2 + known * 32.65 / 365
    for name in ("vat", "baseline_vat"):
        assert sim.calculate(name, 2021)[0] == pytest.approx(expected, abs=0.01)


def test_periods_cannot_claim_the_same_penny():
    sim = spending(
        qualifying_hospitality_spending=1200,
        reduced_hospitality_spending=600,
        # Three independently rounded totals can differ by up to 1.5p.
        intermediate_hospitality_spending=600.02,
    )
    with pytest.raises(ValueError, match="overlap"):
        sim.calculate("vat", 2021)


def test_large_totals_that_add_up_to_the_penny():
    sim = spending(
        restaurants_and_hotels_consumption=100_000.05,
        qualifying_hospitality_spending=100_000.05,
        reduced_hospitality_spending=80_000.09,
        intermediate_hospitality_spending=19_999.96,
    )
    # £80,000.09 × 5% + £19,999.96 × 12.5%
    assert sim.calculate("vat", 2021)[0] == pytest.approx(6500, abs=0.01)


def test_no_split_in_pennies_stops():
    draw = np.random.default_rng(4009)
    people, homes, expected = {}, {}, []
    for i in range(120):
        total = int(draw.integers(1, 10 ** int(draw.integers(3, 9))))
        first = int(draw.integers(0, total + 1))
        meals = int(draw.integers(0, total + 1))
        people[f"p{i}"] = {"age": {2021: 42}}
        homes[f"h{i}"] = {
            "members": [f"p{i}"],
            "restaurants_and_hotels_consumption": {2021: meals / 100},
            "qualifying_hospitality_spending": {2021: meals / 100},
            "recreation_consumption": {2021: (total - meals) / 100},
            "qualifying_admissions_spending": {2021: (total - meals) / 100},
            "reduced_hospitality_spending": {2021: first / 100},
            "intermediate_hospitality_spending": {2021: (total - first) / 100},
        }
        expected.append((first * 0.05 + (total - first) * 0.125) / 100)
    sim = Simulation(situation={"people": people, "households": homes})
    np.testing.assert_allclose(
        sim.calculate("vat", 2021), expected, rtol=1e-6, atol=0.01
    )


def test_a_pound_too_much_still_stops_at_large_totals():
    sim = spending(
        restaurants_and_hotels_consumption=100_000,
        qualifying_hospitality_spending=100_000,
        reduced_hospitality_spending=80_000,
        intermediate_hospitality_spending=20_001,
    )
    with pytest.raises(ValueError, match="overlap"):
        sim.calculate("vat", 2021)


def test_zero_actual_spending_leaves_only_the_other_days():
    sim = spending(qualifying_hospitality_spending=1200, reduced_hospitality_spending=0)
    expected = 1200 * (182 * 0.125 + 5 * 0.2) / 187
    assert sim.calculate("vat", 2021)[0] == pytest.approx(expected, abs=0.01)
