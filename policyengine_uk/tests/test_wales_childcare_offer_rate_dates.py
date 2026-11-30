import pytest

from policyengine_uk.system import system


def hourly_rate(date):
    return system.parameters(date).gov.welsh_government.childcare_offer.hourly_rate


@pytest.mark.parametrize(
    ("date", "rate"),
    [
        ("2025-04-06", 5),
        ("2025-04-07", 6.40),
        ("2026-04-05", 6.40),
        ("2026-04-06", 6.67),
    ],
)
def test_welsh_childcare_offer_uses_the_published_rate_on_its_start_date(date, rate):
    assert hourly_rate(date) == rate


def test_welsh_childcare_offer_projects_the_next_rate_from_april():
    assert hourly_rate("2027-04-05") == 6.67
    # The model rounds the cumulative CPI index before taking the ratio.
    assert hourly_rate("2027-04-06") == pytest.approx(6.67 * 1.0311, abs=0.00005)
