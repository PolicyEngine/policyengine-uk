"""Check cash-rate boundaries before annualising parameters."""

import pytest

from policyengine_uk.tax_benefit_system import statutory_parameters

UC_PATH = "gov.dwp.universal_credit"


@pytest.fixture(scope="module")
def statutory_uc():
    return statutory_parameters().get_child(UC_PATH)


@pytest.mark.parametrize(
    "path,before,after",
    [
        ("standard_allowance.amount.SINGLE_YOUNG", 316.98, 338.58),
        ("standard_allowance.amount.SINGLE_OLD", 400.14, 424.90),
        ("standard_allowance.amount.COUPLE_YOUNG", 497.55, 528.34),
        ("standard_allowance.amount.COUPLE_OLD", 628.10, 666.97),
        ("elements.carer.amount", 201.68, 209.34),
        ("elements.child.amount", 292.81, 303.94),
        ("elements.child.first.higher_amount", 339.00, 351.88),
        ("elements.child.disabled.amount", 158.76, 164.79),
        ("elements.child.severely_disabled.amount", 495.87, 514.71),
        ("elements.childcare.cap.1", 1_031.88, 1_071.09),
        ("elements.childcare.cap.2", 1_768.94, 1_836.16),
        ("elements.disabled.amount", 423.27, 217.26),
        ("elements.housing.non_dep_deduction.amount", 93.02, 96.55),
        ("rebalancing.new_claimant_health_element", None, 217.26),
        ("rebalancing.protected_health_element", None, 429.80),
    ],
)
def test_cash_rates_change_on_6_april_2026(statutory_uc, path, before, after):
    rate = statutory_uc.get_child(path)

    assert rate("2026-04-05") == before
    assert rate("2026-04-06") == after


@pytest.mark.parametrize(
    "path,before,after",
    [
        ("elements.childcare.coverage_rate", 0.70, 0.85),
        ("elements.childcare.cap.1", 532.29, 646.35),
        ("elements.childcare.cap.2", 912.50, 1_108.04),
    ],
)
def test_childcare_rates_change_on_11_april_2016(statutory_uc, path, before, after):
    rate = statutory_uc.get_child(path)

    assert rate("2016-04-10") == before
    assert rate("2016-04-11") == after
