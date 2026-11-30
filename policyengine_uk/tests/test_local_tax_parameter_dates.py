import pytest

from policyengine_uk import CountryTaxBenefitSystem


@pytest.fixture(scope="module")
def parameters():
    return CountryTaxBenefitSystem().parameters


def test_band_d_levels_change_at_the_start_of_the_financial_year(parameters):
    before = parameters("2026-03-31").gov.local_authorities.council_tax.band_d.amounts
    after = parameters("2026-04-01").gov.local_authorities.council_tax.band_d.amounts
    assert before.MAIDSTONE == 2_403.78
    assert after.MAIDSTONE == 2_502.59


def test_scottish_band_h_ratio_changes_on_1_april_2017(parameters):
    before = parameters("2017-03-31").gov.local_authorities.council_tax.band_ratios
    after = parameters("2017-04-01").gov.local_authorities.council_tax.band_ratios
    assert before.scotland.H == 18 / 9
    assert after.scotland.H == 882 / 360
