import pytest
from policyengine_core.parameters import load_parameter_file

from policyengine_uk import CountryTaxBenefitSystem
from policyengine_uk.tax_benefit_system import COUNTRY_DIR


@pytest.fixture(scope="module")
def carer_support_payment_parameters():
    directory = (
        COUNTRY_DIR
        / "parameters"
        / "gov"
        / "social_security_scotland"
        / "carer_support_payment"
    )
    return load_parameter_file(str(directory), name="carer_support_payment")


def test_care_hours_start_at_commencement(carer_support_payment_parameters):
    # SSI 2023/302 regulations 1(2) and 5(2).
    hours = carer_support_payment_parameters.min_hours
    assert hours("2023-11-18") is None
    assert hours("2023-11-19") == 35


@pytest.mark.parametrize(
    "date, weekly_rate",
    [
        ("2023-11-19", 76.75),
        ("2024-04-06", 76.75),
        ("2024-04-07", 81.90),
        ("2025-04-05", 81.90),
        ("2025-04-06", 83.30),
        ("2026-04-04", 83.30),
        ("2026-04-05", 86.45),
    ],
)
def test_stored_weekly_rate_follows_the_award_week(
    date, weekly_rate, carer_support_payment_parameters
):
    # SSI 2023/302 regulation 16(1), SSI 2024/105 regulation 7,
    # SSI 2025/100 regulation 13 and SSI 2026/170 regulation 12.
    assert carer_support_payment_parameters.rate(date) == weekly_rate


@pytest.mark.parametrize(
    "date, weekly_rate",
    [("2024-04-06", 76.75), ("2025-04-05", 81.90), ("2026-04-04", 83.30)],
)
def test_public_weekly_rate_follows_the_award_week(date, weekly_rate):
    csp = CountryTaxBenefitSystem().parameters(date)
    assert csp.gov.social_security_scotland.carer_support_payment.rate == weekly_rate
