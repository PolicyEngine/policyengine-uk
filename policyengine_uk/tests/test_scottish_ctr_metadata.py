from pathlib import Path

import pytest
import yaml


PARAMETERS = (
    Path(__file__).resolve().parents[1]
    / "parameters/gov/local_authorities/scotland/council_tax_reduction"
)


@pytest.mark.parametrize("route", ["pensioner", "working_age"])
def test_scottish_tariff_has_weekly_metadata(route):
    path = PARAMETERS / "means_test/tariff_income" / route / "amount.yaml"
    assert yaml.safe_load(path.read_text())["metadata"]["period"] == "week"


@pytest.mark.parametrize("route", ["working_age", "pensioners/applicable_amount"])
def test_ordinary_family_premium_describes_model_year_2016(route):
    path = PARAMETERS / route / "family_premium.yaml"
    description = yaml.safe_load(path.read_text())["description"]
    assert all(
        text in description for text in ("model year 2016", "£17.45", "30 April")
    )
    assert "unbroken claim" not in description
