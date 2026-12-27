import pytest

from policyengine_uk.tests.test_carers_allowance_supplement import carer, supplement


def test_table():
    rows = []
    for name, year, inputs in [
        ("40 weeks", 2020, {"carers_allowance": 40 * 67.25}),
        ("27 weeks", 2020, {"carers_allowance": 27 * 67.25}),
        (
            "10 weeks beside a pension",
            2021,
            {"age": 70, "state_pension": 3_120, "carers_allowance": 76},
        ),
        (
            "1 week beside a pension",
            2021,
            {"age": 70, "state_pension": 3_120, "carers_allowance": 7.60},
        ),
    ]:
        for hours in (0, 40):
            sim = carer(year, care_hours=hours, **inputs)
            net = sim.calculate("household_net_income", year)[0]
            rows.append(f"{name} {year} care {hours}: {supplement(sim, year):.2f} net {net:.2f}")
    pytest.fail("\n".join(rows))
