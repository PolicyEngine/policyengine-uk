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


def test_surcharge_charges_start_on_the_announced_date(parameters):
    before = parameters("2028-03-31").gov.hmrc.council_tax.high_value_surcharge.amount
    after = parameters("2028-04-01").gov.hmrc.council_tax.high_value_surcharge.amount
    assert before.thresholds == [0]
    assert before.amounts == [0]
    assert after.thresholds == [0, 2_000_000, 2_500_000, 3_500_000, 5_000_000]
    assert after.amounts == [0, 2_500, 3_500, 5_000, 7_500]


def test_surcharge_first_cpi_increase_applies_in_april_2029(parameters):
    before = parameters("2029-03-31")
    after = parameters("2029-04-01")
    lagged_cpi = parameters.get_child("gov.economic_assumptions.indices.obr.lagged_cpi")
    growth = lagged_cpi("2029-01-01") / lagged_cpi("2028-01-01")
    assert before.gov.hmrc.council_tax.high_value_surcharge.amount.amounts[1] == 2_500
    assert after.gov.hmrc.council_tax.high_value_surcharge.amount.amounts[
        1
    ] == pytest.approx(2_500 * growth)


@pytest.mark.parametrize(
    "year,previous,current",
    [
        (2022, 0.008033, 0.008136),
        (2023, 0.008136, 0.008695),
        (2026, 0.009593, 0.010051),
    ],
)
def test_belfast_domestic_poundage_changes_on_1_april(
    parameters, year, previous, current
):
    before = parameters(f"{year}-03-31").gov.local_authorities.domestic_rates.rates
    after = parameters(f"{year}-04-01").gov.local_authorities.domestic_rates.rates
    assert before.BELFAST == previous
    assert after.BELFAST == current
