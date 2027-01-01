"""Start dates of Housing Benefit's non-dependant exemption for armed forces
operations: SI 2013/665 reg 1 in Great Britain, and SR 2016/326 as amended by
SR 2016/432 reg 7 in Northern Ireland. From 2015-16, the first year with
fiscal-year values, the model takes the value on 30 April for the whole year.
The Northern Ireland rule began in the last weeks of 2016-17, so the model
applies it from 2017-18."""

import numpy as np
import pytest
from policyengine_core.parameters import ParameterNode

from policyengine_uk import Simulation
from policyengine_uk.system import COUNTRY_DIR


@pytest.mark.parametrize(
    "country, date, exempt",
    [
        ("great_britain", "2013-03-31", False),
        ("great_britain", "2013-04-01", True),
        ("northern_ireland", "2017-02-19", False),
        ("northern_ireland", "2017-02-20", True),
    ],
)
def test_exemption_start_dates(country, date, exempt):
    # Read the statutory dates before the model samples 30 April.
    deductions = ParameterNode(
        directory_path=str(
            COUNTRY_DIR / "parameters/gov/dwp/housing_benefit/non_dep_deduction"
        )
    )
    exemption = deductions.armed_forces_operations_exemption
    assert getattr(exemption, country)(date) is exempt


@pytest.mark.parametrize(
    "region, year, exempt",
    [
        ("SOUTH_EAST", 2015, True),
        ("WALES", 2015, True),
        ("SCOTLAND", 2015, True),
        ("NORTHERN_IRELAND", 2015, False),
        ("NORTHERN_IRELAND", 2016, False),
        ("NORTHERN_IRELAND", 2017, True),
    ],
)
def test_the_model_applies_the_exemption_by_fiscal_year(region, year, exempt):
    def person(age, away):
        return {
            "age": {year: age},
            "is_away_on_armed_forces_operations": {year: away},
            "current_education": {year: "NOT_IN_EDUCATION"},
        }

    simulation = Simulation(
        situation={
            "people": {"son": person(23, True), "brother": person(24, False)},
            "benunits": {
                name: {
                    "members": [name],
                    "universal_credit_pre_benefit_cap": {year: 0},
                    # Otherwise each gets Jobseeker's Allowance in Northern
                    # Ireland before 2018, which exempts a person under 25.
                    "claims_all_entitled_benefits": {year: False},
                }
                for name in ("son", "brother")
            },
            "households": {
                "home": {"members": ["son", "brother"], "region": {year: region}}
            },
        }
    )
    np.testing.assert_array_equal(
        simulation.calculate("housing_benefit_non_dep_deduction_exempt", year),
        [exempt, False],
    )
