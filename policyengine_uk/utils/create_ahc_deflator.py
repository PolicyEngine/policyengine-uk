"""Derive gov.economic_assumptions.yoy_growth.obr.consumer_price_index_ahc.

DWP's HBAI deflates after-housing-costs incomes by CPI excluding rents,
maintenance and repairs, and water charges. The OBR does not forecast that
index, so this script derives it:

- Outturn years are calendar-year averages of the monthly index, growth taken
  on the previous calendar year. The index is ONS ad hoc 2863 (sheet 1a) to
  April 2025 and ad hoc 3582 (Table 1) from May 2025.
- Forecast years remove rents (OBR actual rents), water (Ofwat bills) and
  maintenance and repair (assumed to grow with CPI) from OBR CPI growth,
  using ONS CPI item weights rolled forward each year by relative prices.

Run ``python -m policyengine_uk.utils.create_ahc_deflator`` and copy the
``modified_cpi_yoy`` column, rounded to four decimal places, into
yoy_growth.yaml. policyengine_uk/tests/test_ahc_deflator.py checks that the
stored values match.
"""

import pandas as pd
import numpy as np

from policyengine_uk.system import system

# Source: ONS, Consumer Price Indices series excluding rents, maintenance
# repairs and water charges (2015=100): ad hoc 2863 (January 1996 to April
# 2025, sheet 1a), the release DWP's HBAI methodology links to, then ad hoc
# 3582 (February 2007 to June 2026, Table 1) from May 2025. Both give 138.8 for
# April 2025. Do not use ad hoc 3582 for earlier months: to March 2025 the
# index column in its Table 1 repeats Table 2, the series that includes
# mortgage interest payments and rents, and it disagrees with Table 1's own
# 12-month rates.
# Calendar-year averages of the monthly index; growth is on the previous
# calendar-year average (2008 average: 84.8667).
historical_modified_cpi = pd.DataFrame(
    {
        "period": [f"{year}-01-01" for year in range(2009, 2026)],
        "modified_cpi_index": [
            86.65,
            89.625,
            93.7333,
            96.2917,
            98.8,
            100.1667,
            100.0083,
            100.575,
            103.4333,
            106.1583,
            108.175,
            109.0667,
            112.025,
            122.9,
            132.075,
            134.9583,
            138.9917,
        ],
        "modified_cpi_yoy": [
            0.021,
            0.0343,
            0.0458,
            0.0273,
            0.026,
            0.0138,
            -0.0016,
            0.0057,
            0.0284,
            0.0263,
            0.019,
            0.0082,
            0.0271,
            0.0971,
            0.0747,
            0.0218,
            0.0299,
        ],
    }
)

# Source: ONS Consumer price inflation, updating weights: Annex A, Tables W1 to W3
initial_weights = {
    "w_water": 9.7399 / 1000,
    "w_rent": 81.4551 / 1000,
    "w_repair": 2.9902 / 1000,
}

cpi = system.parameters.gov.economic_assumptions.indices.obr.consumer_price_index
water_index = system.parameters.gov.economic_assumptions.indices.ofwat.water_bills
rent_index = system.parameters.gov.economic_assumptions.indices.obr.rent


def get_parameter_values(param, start_year, end_year):
    values = {}
    for year in range(start_year, end_year + 1):
        instant = f"{year}-01-01"
        value = param(instant)
        if value is not None:
            values[year] = value
    return values


def create_modified_cpi_forecast(
    cpi_parameter,
    water_index_parameter,
    rent_index_parameter,
    historical_modified_cpi,
    initial_weights,
    forecast_start_year=2026,
    forecast_end_year=2031,
):
    cpi_values = get_parameter_values(
        cpi_parameter, forecast_start_year, forecast_end_year
    )
    water_values = get_parameter_values(
        water_index_parameter, forecast_start_year, forecast_end_year
    )
    rent_values = get_parameter_values(
        rent_index_parameter, forecast_start_year, forecast_end_year
    )

    last_historical_year = forecast_start_year - 1
    last_cpi = cpi_parameter(f"{last_historical_year}-01-01")
    last_water = water_index_parameter(f"{last_historical_year}-01-01")
    last_rent = rent_index_parameter(f"{last_historical_year}-01-01")

    results = []
    for _, row in historical_modified_cpi.iterrows():
        results.append(
            {
                "period": row["period"],
                "modified_cpi_index": row["modified_cpi_index"],
                "modified_cpi_yoy": row["modified_cpi_yoy"],
                "data_type": "historical",
            }
        )

    last_historical = historical_modified_cpi.iloc[-1]
    last_modified_index = last_historical["modified_cpi_index"]

    current_weights = initial_weights.copy()
    current_weights["w_other"] = 1 - (
        current_weights["w_water"]
        + current_weights["w_repair"]
        + current_weights["w_rent"]
    )

    forecast_years = sorted(cpi_values.keys())
    prev_cpi = last_cpi
    prev_water_index = last_water
    prev_rent_index = last_rent

    for year in forecast_years:
        current_cpi = cpi_values[year]
        current_water_index = water_values.get(year)
        current_rent_index = rent_values.get(year)

        pi_total = (current_cpi / prev_cpi) - 1
        pi_repair = pi_total  # Use CPI for maintenance and repair
        pi_water = (current_water_index / prev_water_index) - 1
        pi_rent = (current_rent_index / prev_rent_index) - 1

        housing_contribution = (
            current_weights["w_water"] * pi_water
            + current_weights["w_repair"] * pi_repair
            + current_weights["w_rent"] * pi_rent
        )

        pi_other = (pi_total - housing_contribution) / current_weights["w_other"]

        new_modified_index = last_modified_index * (1 + pi_other)

        if len(results) >= 1:
            prev_year_value = results[-1]["modified_cpi_index"]
            modified_cpi_yoy = (new_modified_index / prev_year_value) - 1
        else:
            modified_cpi_yoy = np.nan

        results.append(
            {
                "period": f"{year}-01-01",
                "year": int(year),
                "modified_cpi_index": new_modified_index,
                "modified_cpi_yoy": modified_cpi_yoy,
                "original_cpi_yoy": pi_total,
                "data_type": "forecast",
                "pi_other": pi_other,
                "pi_total": pi_total,
                "pi_rent": pi_rent,
                "pi_water": pi_water,
                "pi_repair": pi_repair,
            }
        )

        total_weighted_growth = (
            current_weights["w_water"] * (1 + pi_water)
            + current_weights["w_rent"] * (1 + pi_rent)
            + current_weights["w_repair"] * (1 + pi_repair)
            + current_weights["w_other"] * (1 + pi_other)
        )

        current_weights["w_water"] = (
            current_weights["w_water"] * (1 + pi_water) / total_weighted_growth
        )
        current_weights["w_rent"] = (
            current_weights["w_rent"] * (1 + pi_rent) / total_weighted_growth
        )
        current_weights["w_repair"] = (
            current_weights["w_repair"] * (1 + pi_repair) / total_weighted_growth
        )
        current_weights["w_other"] = (
            current_weights["w_other"] * (1 + pi_other) / total_weighted_growth
        )

        last_modified_index = new_modified_index
        prev_cpi = current_cpi
        prev_water_index = current_water_index
        prev_rent_index = current_rent_index

    return pd.DataFrame(results)


if __name__ == "__main__":
    modified_cpi_forecast = create_modified_cpi_forecast(
        cpi, water_index, rent_index, historical_modified_cpi, initial_weights
    )
    print(modified_cpi_forecast.to_string(index=False))
