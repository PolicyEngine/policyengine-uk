from datetime import date, timedelta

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
    for name in ("vat", "baseline_vat"):
        assert sim.calculate(name, 2021)[0] == pytest.approx(expected, abs=0.01)


def test_periods_cannot_claim_the_same_penny():
    sim = spending(
        qualifying_hospitality_spending=1200,
        reduced_hospitality_spending=600,
        intermediate_hospitality_spending=600.01,
    )
    with pytest.raises(ValueError, match="overlap"):
        sim.calculate("vat", 2021)


def test_zero_actual_spending_leaves_only_the_other_days():
    sim = spending(qualifying_hospitality_spending=1200, reduced_hospitality_spending=0)
    expected = 1200 * (182 * 0.125 + 5 * 0.2) / 187
    assert sim.calculate("vat", 2021)[0] == pytest.approx(expected, abs=0.01)
