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


def test_welsh_band_i_begins_in_2005_and_other_ratios_already_apply(parameters):
    start = parameters("1993-04-01").gov.local_authorities.council_tax.band_ratios.wales
    before = parameters(
        "2005-03-31"
    ).gov.local_authorities.council_tax.band_ratios.wales
    after = parameters("2005-04-01").gov.local_authorities.council_tax.band_ratios.wales
    statutory_ratios = [6 / 9, 7 / 9, 8 / 9, 1, 11 / 9, 13 / 9, 15 / 9, 2]
    for band, ratio in zip("ABCDEFGH", statutory_ratios):
        assert getattr(start, band, None) == pytest.approx(ratio)
        assert getattr(before, band) == pytest.approx(ratio)
        assert getattr(after, band) == pytest.approx(ratio)
    assert not hasattr(before, "I")
    assert after.I == pytest.approx(21 / 9)


def test_welsh_no_resident_discount_changes_on_1_april_2026(parameters):
    before = parameters("2026-03-31").gov.local_authorities.council_tax.discounts
    after = parameters("2026-04-01").gov.local_authorities.council_tax.discounts
    assert (
        before.no_resident_multiple.wales * before.appropriate_percentage.wales == 0.5
    )
    assert after.no_resident_multiple.wales * after.appropriate_percentage.wales == 0
