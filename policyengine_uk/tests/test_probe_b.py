import pandas as pd
import pytest

from policyengine_uk import Simulation
from policyengine_uk.data.dataset_schema import UKSingleYearDataset
from policyengine_uk.data.economic_assumptions import extend_single_year_dataset
from policyengine_uk.system import system


@pytest.mark.parametrize("year, pay, employer, unused, charge", [
    (2022, 180_000, 20_000, 50_194.09, 0),
    (2022, 60_000, 43_000, 2_716.36, 283.64),
    (2022, 315_000, 11_000, 449.75, 6_550.25),
    (2020, 60_000, 41_035, 1_034.79, 0.21),
])
def test_body_pensions(year, pay, employer, unused, charge):
    s = Simulation(situation={
        "people": {"a": {"age": {year: 45}, "employment_income": {year: pay}, "employer_pension_contributions": {year: employer}}},
        "benunits": {"b": {"members": ["a"]}}, "households": {"h": {"members": ["a"]}}})
    if unused is not None:
        assert s.calculate("unused_pension_annual_allowance", year)[0] == pytest.approx(unused, abs=0.05)
    if charge is not None:
        assert s.calculate("pension_annual_allowance_chargeable_amount", year)[0] == pytest.approx(charge, abs=0.05)


def test_body_pay():
    s = Simulation(situation={"people": {"a": {"age": {2019: 40}, "employment_income": {2019: 30_000}}},
        "benunits": {"b": {"members": ["a"]}}, "households": {"h": {"members": ["a"]}}})
    assert s.calculate("employment_income", 2025)[0] == pytest.approx(38_738, abs=1)


@pytest.mark.parametrize("start", [2020, 2021])
def test_datasets(start):
    data = UKSingleYearDataset(
        person=pd.DataFrame({"person_id": [1], "person_benunit_id": [1], "person_household_id": [1], "age": [40],
            "employment_income": [30_000.0], "student_loan_repayments": [500.0], "defined_benefit_pension_input_amount": [1_000.0]}),
        benunit=pd.DataFrame({"benunit_id": [1]}),
        household=pd.DataFrame({"household_id": [1], "household_weight": [1.0], "region": ["LONDON"], "tenure_type": ["RENT_PRIVATELY"],
            "rent": [12_000.0], "council_tax": [1_500.0], "housing_service_charges": [1_000.0]}),
        fiscal_year=start)
    p = extend_single_year_dataset(data, system.parameters, end_year=2025)
    out = {y: [round(p[y].person[c].item(), 2) for c in ("employment_income", "student_loan_repayments", "defined_benefit_pension_input_amount")] + [round(p[y].household["housing_service_charges"].item(), 2)] for y in range(start, 2026)}
    if start == 2021:
        assert out[2022] == pytest.approx([31_842, 530.70, 1_061.40, 1_050.20], abs=0.02), out
        assert out[2025][3] == pytest.approx(1_244.40, abs=0.05), out
    else:
        assert out[2021][:3] == pytest.approx([31_506, 525.10, 1_050.20], abs=0.02), out
        assert out[2022][3] / out[2021][3] == pytest.approx(1.0502, abs=1e-4), out
