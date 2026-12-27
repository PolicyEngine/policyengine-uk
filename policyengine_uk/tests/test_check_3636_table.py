"""Throwaway table. Fails on purpose."""

from policyengine_uk import Simulation


def carer(year, **inputs):
    person = {"age": 45, "care_hours": 40, **inputs}
    return Simulation(
        situation={
            "people": {"carer": {k: {year: v} for k, v in person.items()}},
            "benunits": {"family": {"members": ["carer"]}},
            "households": {
                "home": {"members": ["carer"], "country": {year: "ENGLAND"}}
            },
        }
    )


HOMES = {
    "2022 even 1100": ("2022", 13200, 6000, {}),
    "2022 700/1500": ("2022", 13200, 5884.80, {}),
    "2022 700/1500 entered": (
        "2022",
        13200,
        5884.80,
        {"ni_class_1_employee": 372.20},
    ),
    "2023 even 1131": ("2023", 13572, 6027.84, {}),
    "2023 even 1131 entered": (
        "2023",
        13572,
        6027.84,
        {"ni_class_1_employee": 114.54},
    ),
    "2023 weekly 261": ("2023", 13572, 6027.84, {"ni_class_1_employee": 114.27}),
}


def test_table():
    rows = []
    for name, (year, pay, care, extra) in HOMES.items():
        sim = carer(
            year, employment_income=pay, carers_allowance_care_charges=care, **extra
        )
        rows.append(
            f"{name}: weekly {sim.calculate('carers_allowance_earnings', year)[0] / 52:.4f}"
            f" award {sim.calculate('carers_allowance', year)[0]:.2f}"
        )
    # Declared directors in 2020-21, £1,000 a month.
    for pension in (10085.0, 10086.0, 10087.0, 10088.0):
        sim = carer(
            "2020",
            employment_income=12000,
            employee_pension_contributions=pension,
            is_full_year_category_a_director=True,
        )
        rows.append(
            f"2020 director pension {pension}: weekly"
            f" {sim.calculate('carers_allowance_earnings', '2020')[0] / 52:.4f}"
            f" award {sim.calculate('carers_allowance', '2020')[0]:.2f}"
        )
    assert False, "\n" + "\n".join(rows)
