"""Start dates of Housing Benefit's non-dependant exemption for armed forces
operations: SI 2013/665 reg 1 in Great Britain, and SR 2016/326 as amended by
SR 2016/432 reg 7 in Northern Ireland."""

import pytest
from policyengine_core.parameters import ParameterNode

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
