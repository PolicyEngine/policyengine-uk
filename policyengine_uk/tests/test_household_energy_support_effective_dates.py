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


@pytest.mark.parametrize(
    "date, expected",
    [
        ("2022-03-31", 140),
        ("2022-04-01", 0),
        ("2022-07-06", 0),
        ("2022-07-07", 150),
        ("2026-03-31", 150),
        ("2026-04-01", 150),
        ("2027-04-01", 150),
    ],
)
def test_warm_home_discount_dates(parameters, date, expected):
    assert parameters(date).gov.ofgem.warm_home_discount.amount == expected
