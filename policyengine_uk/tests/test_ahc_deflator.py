import pytest

from policyengine_uk import parameters
from policyengine_uk.tests.test_absolute_poverty_fye2011_reference import (
    MONTHLY_DEFLATOR as DEFLATOR_TO_FYE_2021,
)
from policyengine_uk.tests.test_absolute_poverty_reference_year import (
    DEFLATOR as DEFLATOR_FROM_FYE_2022,
)
from policyengine_uk.utils import create_ahc_deflator

AHC_GROWTH = parameters.gov.economic_assumptions.yoy_growth.obr.consumer_price_index_ahc


def _derived_growth():
    table = create_ahc_deflator.create_modified_cpi_forecast(
        create_ahc_deflator.cpi,
        create_ahc_deflator.water_index,
        create_ahc_deflator.rent_index,
        create_ahc_deflator.historical_modified_cpi,
        create_ahc_deflator.initial_weights,
    )
    return {
        int(row["period"][:4]): row["modified_cpi_yoy"] for _, row in table.iterrows()
    }


def test_stored_ahc_cpi_growth_matches_the_documented_derivation():
    # The OBR does not publish CPI excluding housing costs. Every stored value
    # must be the ONS outturn or the output of create_ahc_deflator.py, so that
    # updating CPI, rent or water bill forecasts without rerunning the script
    # fails here.
    derived = _derived_growth()
    assert sorted(derived) == list(range(2009, 2032))
    for year, growth in derived.items():
        assert AHC_GROWTH(f"{year}-01-01") == pytest.approx(
            round(growth, 4), abs=1e-9
        ), year


def test_outturn_growth_follows_the_ons_index_levels():
    # ONS ad hoc 2863, sheet 1a: the 2008 average of the monthly index.
    previous = 84.8667
    for _, row in create_ahc_deflator.historical_modified_cpi.iterrows():
        level = row["modified_cpi_index"]
        assert row["modified_cpi_yoy"] == pytest.approx(level / previous - 1, abs=6e-5)
        previous = level


def test_outturn_growth_matches_the_deflator_dwp_uses():
    # The monthly deflators that the absolute poverty tests hold: DWP's own list
    # to March 2021, then ONS ad hoc 2863 to March 2025, whose financial-year
    # averages those tests check against DWP's annual deflators. DWP keeps two
    # 2019 months that ONS later revised by 0.1, which moves a year's growth by
    # up to 0.00015. The before housing costs series would miss 2022 by 0.0044.
    deflator = {**DEFLATOR_TO_FYE_2021["ahc"], **DEFLATOR_FROM_FYE_2022["ahc"]}
    calendar_years = {
        # January to March belong to the financial year before.
        year: deflator[year - 1][9:] + deflator[year][:9]
        for year in range(2011, 2025)
    }
    average = {year: sum(months) / 12 for year, months in calendar_years.items()}
    for year in range(2012, 2025):
        assert AHC_GROWTH(f"{year}-01-01") == pytest.approx(
            average[year] / average[year - 1] - 1, abs=2.5e-4
        ), year


def test_ahc_cpi_growth_2026_removes_rents_from_cpi():
    # OBR October 2026: calendar-2026 CPI 3.11%, actual rents 3.65%. Rents grow
    # faster than CPI, so removing them leaves lower growth than CPI.
    cpi_growth = parameters.gov.economic_assumptions.yoy_growth.obr.consumer_price_index
    assert AHC_GROWTH("2026-01-01") == pytest.approx(0.0304, abs=1e-9)
    assert AHC_GROWTH("2026-01-01") < cpi_growth("2026-01-01")
