import pytest

from policyengine_uk import CountryTaxBenefitSystem


@pytest.fixture(scope="module")
def parameters():
    return CountryTaxBenefitSystem().parameters


@pytest.mark.parametrize(
    "date, expected",
    [
        ("2027-01-03", 0),
        ("2027-01-04", 100),
        ("2027-05-31", 100),
        ("2027-06-01", 0),
    ],
)
def test_household_energy_payment_dates(parameters, date, expected):
    assert parameters(date).gov.treasury.household_energy_payment.amount == expected


@pytest.mark.parametrize(
    "date, expected",
    [
        ("2022-03-31", 0),
        ("2022-04-01", 150),
        ("2022-09-30", 150),
        ("2022-10-01", 0),
    ],
)
def test_council_tax_rebate_dates(parameters, date, expected):
    rebate = parameters(date).gov.treasury.energy_bills_rebate.council_tax_rebate
    assert rebate.amount == expected
