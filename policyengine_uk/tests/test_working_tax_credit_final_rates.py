import pytest

from policyengine_uk.system import system


@pytest.mark.parametrize(
    "name,previous,final",
    [
        ("basic", 2_280, 2_435),
        ("couple", 2_340, 2_500),
        ("disabled", 3_685, 3_935),
        ("lone_parent", 2_340, 2_500),
        ("severely_disabled", 1_595, 1_705),
        ("worker", 950, 1_015),
    ],
)
def test_final_rate_starts_on_6_april_2024(name, previous, final):
    """Check the Schedule 2 rates at uprating and through the final day."""
    # The baseline tree retains calendar dates for annual parameters.
    elements = (
        system.parameters.baseline.gov.dwp.tax_credits.working_tax_credit.elements
    )
    element = getattr(elements, name)
    assert (element("2024-04-05"), element("2024-04-06")) == (previous, final)
    assert element("2025-04-05") == final
    assert element("2026-04-06") == final


def test_tax_credit_awards_end_on_5_april_2025():
    """Check the date on which tax credit awards stop."""
    active = system.parameters.baseline.gov.dwp.tax_credits.active
    assert active("2025-04-05")
    assert not active("2025-04-06")
