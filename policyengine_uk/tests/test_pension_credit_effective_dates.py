import pytest

from policyengine_uk import CountryTaxBenefitSystem


@pytest.fixture(scope="module")
def pension_credit_rates():
    tax_benefit_system = CountryTaxBenefitSystem()
    tax_benefit_system.reset_parameters()
    return tax_benefit_system.parameters.gov.dwp.pension_credit


def test_capital_disregard_rises_on_2_november_2009(pension_credit_rates):
    threshold = pension_credit_rates.income.capital.lower_threshold
    assert threshold("2009-11-01") == 6_000
    assert threshold("2009-11-02") == 10_000
