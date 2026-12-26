"""A payroll tax report describes its own year only (#2108).

A dataset's report stays in the year it was made for. Each projected year has
its own wages, so it uses the model's estimate instead of a copy of the report.
Reports supplied for several years each apply to their own year.
"""

import h5py
import numpy as np
import pandas as pd
import pytest

from policyengine_uk import Microsimulation, parameters
from policyengine_uk.data import UKMultiYearDataset, UKSingleYearDataset
from policyengine_uk.data.economic_assumptions import extend_single_year_dataset
from policyengine_uk.scenarios import no_economic_assumptions
from policyengine_uk.system import system

REPORT = "employment_income_tax_paid"
EARNINGS = "uc_individual_earned_income_before_mif"
WAGES = 17_570.0
# 20% of wages above the 12,570 personal allowance, in 2025-26 and 2026-27.
ESTIMATED_TAX = 1_000.0
REPORTS = pytest.mark.parametrize("report", [0.0, 800.0])


def _dataset(report=None, year=2025, size=1):
    ids = np.arange(1, size + 1)
    person = {
        "person_id": ids,
        "person_benunit_id": ids,
        "person_household_id": ids,
        "age": 40,
        "employment_income": WAGES,
    }
    if report is not None:
        person[REPORT] = report
    return UKSingleYearDataset(
        person=pd.DataFrame(person),
        benunit=pd.DataFrame({"benunit_id": ids}),
        household=pd.DataFrame(
            {
                "household_id": ids,
                "household_weight": 1.0,
                "region": "LONDON",
                "tenure_type": "OWNED_OUTRIGHT",
                "rent": 0.0,
                "council_tax": 0.0,
            }
        ),
        fiscal_year=year,
    )


def _amount(simulation, variable, year):
    return simulation.calculate(variable, year).values[0]


@REPORTS
def test_projected_years_do_not_copy_a_payroll_report(report):
    extended = extend_single_year_dataset(_dataset(report), parameters, end_year=2027)

    assert extended[2025].person[REPORT].tolist() == [report]
    for year in (2026, 2027):
        assert REPORT not in extended[year].person.columns


@REPORTS
def test_a_projected_year_uses_the_estimate_not_the_report(report):
    reported = Microsimulation(dataset=_dataset(report))
    estimated = Microsimulation(dataset=_dataset())

    # The report replaces the estimate in its own year.
    assert _amount(reported, EARNINGS, 2025) - _amount(
        estimated, EARNINGS, 2025
    ) == pytest.approx(ESTIMATED_TAX - report, abs=0.01)
    # A projected year has no report, so its earnings match the estimate.
    assert _amount(reported, REPORT, 2026) == -1
    assert _amount(reported, EARNINGS, 2026) == pytest.approx(
        _amount(estimated, EARNINGS, 2026), abs=0.01
    )


@pytest.mark.parametrize(
    "reports", [{2025: 0.0, 2026: 800.0}, {2025: 800.0, 2026: 0.0}]
)
def test_reports_supplied_for_each_year_apply_in_each_year(reports):
    reported = Microsimulation(
        dataset=UKMultiYearDataset(
            datasets=[_dataset(report, year) for year, report in reports.items()]
        )
    )
    estimated = Microsimulation(
        dataset=UKMultiYearDataset(datasets=[_dataset(year=year) for year in reports])
    )

    for year, report in reports.items():
        assert _amount(reported, REPORT, year) == report
        assert _amount(reported, EARNINGS, year) - _amount(
            estimated, EARNINGS, year
        ) == pytest.approx(ESTIMATED_TAX - report, abs=0.01)


def _write_base_year(file, dataset):
    for name, values in dataset.load().items():
        if values.dtype.kind in "OU":
            possible_values = system.variables[name].possible_values
            values = possible_values.encode(np.asarray(values))
        file.create_dataset(f"{name}/2025", data=values)


@pytest.mark.parametrize("ids", [[1, 2], [1.0, 2_147_483_649.0]])
def test_core_reports_follow_person_ids_when_rows_change(tmp_path, ids):
    path = tmp_path / "reordered.h5"
    with h5py.File(path, "w") as file:
        base = _dataset(size=2)
        base.person["person_id"] = ids
        _write_base_year(file, base)
        file.create_dataset("person_id/2026", data=ids[::-1])
        file.create_dataset(f"{REPORT}/2026", data=[800, 0])
        # No IDs in 2027, so these rows follow the original order.
        file.create_dataset(f"{REPORT}/2027", data=[800, 0])

    sim = Microsimulation(dataset=path, scenario=no_economic_assumptions)
    assert sim.calculate(REPORT, 2027).tolist() == [800, 0]
    assert sim.calculate(EARNINGS, 2026).tolist() == pytest.approx(
        [17_170, 16_370], abs=0.01
    )
    assert sim.dataset[2026].person[REPORT].tolist() == [0, 800]


@pytest.mark.parametrize("first, second", [(0, 800), (800, 0)])
def test_core_file_keeps_each_years_payroll_report(tmp_path, first, second):
    path = tmp_path / "payroll.h5"
    with h5py.File(path, "w") as file:
        _write_base_year(file, _dataset(first))
        file.create_dataset(f"{REPORT}/2026", data=[second])
        file.create_dataset(f"{REPORT}/2033", data=[300])

    sim = Microsimulation(dataset=path, scenario=no_economic_assumptions)

    # Frozen wages of £17,570 less £400 NI and each year's payroll tax.
    for year, report in [(2025, first), (2026, second)]:
        assert _amount(sim, EARNINGS, year) == pytest.approx(17_170 - report, abs=0.01)
        assert _amount(sim, REPORT, year) == report
        assert sim.dataset[year].person[REPORT].tolist() == [report]
    assert _amount(sim, REPORT, 2027) == -1
    assert _amount(sim, REPORT, 2033) == 300
