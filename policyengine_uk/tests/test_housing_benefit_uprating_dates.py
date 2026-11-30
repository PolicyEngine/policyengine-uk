from pathlib import Path

import pytest
from policyengine_core.parameters import load_parameter_file

from policyengine_uk import CountryTaxBenefitSystem


@pytest.fixture(scope="module")
def timelines():
    return CountryTaxBenefitSystem().projected_timelines


# The 2025 and 2026 Up-rating Orders set these weekly amounts in both
# Great Britain and Northern Ireland. Article 1 of each 2026 Order starts
# the new rates on 6 April where rent is due weekly or in multiples of a week.
@pytest.mark.parametrize(
    "path,old_rate,new_rate",
    [
        ("allowances.single.younger", 72.90, 75.65),
        ("allowances.single.older", 92.05, 95.55),
        ("allowances.lone_parent.younger", 72.90, 75.65),
        ("allowances.lone_parent.older", 92.05, 95.55),
        ("allowances.couple.younger", 110.15, 114.35),
        ("allowances.couple.older", 144.65, 150.15),
        ("allowances.single.aged", 244.40, 256.00),
        ("allowances.single.aged_from_cutoff", 227.10, 238.00),
        ("allowances.lone_parent.aged", 244.40, 256.00),
        ("allowances.lone_parent.aged_from_cutoff", 227.10, 238.00),
        ("allowances.couple.aged", 366.00, 383.35),
        ("allowances.couple.aged_from_cutoff", 346.60, 363.25),
        ("premiums.disabled_child", 81.37, 84.46),
        ("premiums.enhanced_disabled_child", 32.75, 33.99),
        ("premiums.family.amount", 19.48, 20.22),
    ],
)
def test_housing_benefit_rates_for_weekly_rents_change_on_6_april(
    timelines, path, old_rate, new_rate
):
    timeline = timelines[f"gov.dwp.housing_benefit.{path}"]
    assert next(e.value for e in timeline if e.instant_str <= "2026-04-05") == old_rate
    assert next(e.value for e in timeline if e.instant_str <= "2026-04-06") == new_rate


@pytest.mark.parametrize("threshold,age", [("older", 25), ("younger", 18)])
def test_working_age_thresholds_start_with_the_2006_regulations(threshold, age):
    # Regulation 1 starts the GB scheme on 6 March 2006. Schedule 3 gives
    # 25 for single claimants and 18 for lone parents and couples.
    parameter_folder = (
        Path(__file__).resolve().parents[1]
        / "parameters/gov/dwp/housing_benefit/allowances/age_threshold"
    )
    parameter = load_parameter_file(
        str(parameter_folder / f"{threshold}.yaml"), name=threshold
    )
    assert parameter("2006-03-06") == age
