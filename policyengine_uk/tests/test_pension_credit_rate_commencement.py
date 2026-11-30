import pytest

from policyengine_uk.tax_benefit_system import statutory_parameters


@pytest.mark.parametrize(
    ("path", "old_rate", "new_rate"),
    [
        ("minimum_guarantee.SINGLE", 227.10, 238.00),
        ("minimum_guarantee.COUPLE", 346.60, 363.25),
        ("carer.addition", 46.40, 48.15),
        ("severe_disability.addition", 82.90, 86.05),
        ("child.addition", 67.42, 69.98),
        ("child.first.addition", 78.10, 81.07),
        ("child.disability.addition", 36.54, 37.93),
        ("child.disability.severe.addition", 114.12, 118.46),
    ],
)
def test_2026_rates_start_at_the_benefit_week_cutoff(path, old_rate, new_rate):
    """Articles 1(3)(k) and 29 of SI 2026/148 set the weekly rates and cutoff."""
    guarantee = statutory_parameters().gov.dwp.pension_credit.guarantee_credit
    rate = guarantee.get_child(path)
    assert rate("2026-04-05") == old_rate
    assert rate("2026-04-06") == new_rate
