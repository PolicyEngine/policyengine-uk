from policyengine_uk import Simulation

Y = 2024


def run(student_pay, spouse_pay, hours=None):
    p = {
        "s": {
            "age": {Y: 30},
            "maintenance_loan_in_higher_education": {Y: True},
            "employment_income": {Y: student_pay},
        },
        "w": {"age": {Y: 32}, "employment_income": {Y: spouse_pay}},
    }
    s = Simulation(
        situation={
            "people": p,
            "benunits": {"b": {"members": ["s", "w"], "is_married": {Y: True}}},
            "households": {"h": {"members": ["s", "w"], "region": {Y: "NORTH_WEST"}}},
        }
    )
    names = ("maintenance_loan", "maintenance_loan_household_income")
    return [[round(float(v), 2) for v in s.calculate(n, Y)] for n in names]


def test_probe():
    out = [f"CASE {a}: {run(*a)}" for a in ((2_105, 25_000), (0, 25_000), (8_000, 25_000), (15_000, 25_000), (2_105, 40_000))]
    assert False, "\n" + "\n".join(out)
