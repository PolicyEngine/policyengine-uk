import pytest
from policyengine_core import periods

from policyengine_uk import Simulation
from policyengine_uk.system import system
from policyengine_uk.variables.gov.dwp.universal_credit.deductions._deduction_amounts import (
    reference_standard_allowance,
)


@pytest.mark.parametrize(
    "date, expected",
    [
        ("2019-04-07", 72.16),
        ("2019-04-08", 73.89),
        ("2020-04-05", 73.89),
        ("2020-04-06", 75.15),
    ],
)
def test_housing_cost_contribution_changes_after_the_end_of_2019_20(date, expected):
    housing = system.parameters.baseline.gov.dwp.universal_credit.elements.housing

    assert housing.non_dep_deduction.amount(date) == expected


@pytest.mark.parametrize(
    "date, lower, higher",
    [("2018-05-07", 192, 397), ("2018-05-08", 198, 409)],
)
def test_northern_ireland_work_allowance_changes_on_8_may_2018(date, lower, higher):
    means_test = system.parameters.baseline.gov.dwp.universal_credit.means_test
    rates = means_test.work_allowance.northern_ireland

    assert rates.with_housing(date) == lower
    assert rates.without_housing(date) == higher


@pytest.mark.parametrize(
    "parameter_path, date, expected",
    [
        ("child.first.higher_amount", "2014-01-01", 272.08),
        ("child.first.higher_amount", "2014-04-07", 274.58),
        ("child.amount", "2014-01-01", 226.67),
        ("child.amount", "2014-04-07", 229.17),
        ("carer.amount", "2014-01-01", 144.70),
        ("carer.amount", "2014-04-07", 148.61),
        ("disabled.amount", "2014-01-01", 303.66),
        ("disabled.amount", "2014-04-07", 311.86),
        ("child.disabled.amount", "2014-01-01", 123.62),
        ("child.disabled.amount", "2014-04-07", 124.86),
    ],
)
def test_2014_element_amounts_on_reference_dates(parameter_path, date, expected):
    amount = system.parameters.baseline.gov.dwp.universal_credit.elements
    for name in parameter_path.split("."):
        amount = getattr(amount, name)

    assert amount(date) == expected


def test_2014_advance_reference_allowance_matches_annual_sample():
    year = 2014
    simulation = Simulation(
        situation={
            "people": {
                "claimant": {
                    "age": {year: 25},
                    "is_uc_single_or_joint_claimant": {year: True},
                },
            },
        },
    )
    benunit = simulation.populations["benunit"]
    reference = reference_standard_allowance(
        benunit, periods.period(year), simulation.tax_benefit_system.parameters
    )

    assert simulation.calculate("uc_standard_allowance", year)[0] == pytest.approx(
        3_738.60, abs=0.01
    )
    assert reference[0] == pytest.approx(3_738.60, abs=0.01)
