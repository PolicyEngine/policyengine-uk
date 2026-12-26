import pytest

from policyengine_uk import Simulation

ROWS = [
    # year, inputs, annual rate by law
    (2018, dict(employment_income=35_000, savings_interest_income=3_000), 0.04716667),
    (2025, dict(employment_income=35_000, savings_interest_income=3_000), 0.04518487),
    (2018, dict(employment_income=40_000, payroll_giving=2_000, files_tax_return=True), 0.05166667),
    (2025, dict(employment_income=40_000, payroll_giving=2_000, files_tax_return=True), 0.04913657),
    (2018, dict(employment_income=18_000, course=1), 0.06216667),
    (2018, dict(employment_income=45_000), 0.06216667),
    (2025, dict(employment_income=49_130), 0.06379738),
    (2026, dict(employment_income=40_000), 0.05080106),
]


@pytest.mark.parametrize("year, inputs, law", ROWS)
def test_row(year, inputs, law):
    inputs = dict(inputs)
    course = inputs.pop("course", 0)
    person = dict(
        age=30,
        student_loan_plan="PLAN_2",
        student_loan_balance=40_000,
        in_plan_2_course_period=course,
        **inputs,
    )
    sim = Simulation(
        situation={
            "people": {"p": {k: {year: v} for k, v in person.items()}},
            "benunits": {"b": {"members": ["p"]}},
            "households": {"h": {"members": ["p"]}},
        }
    )
    got = float(sim.calculate("plan_2_interest_rate", year)[0])
    assert got == pytest.approx(law, abs=6e-7), (year, inputs, got, law)
