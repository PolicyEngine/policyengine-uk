import pytest
from policyengine_core.parameters import load_parameter_file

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
