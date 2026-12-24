from policyengine_uk import Simulation


def test_probe():
    y = 2020
    s = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {y: 40},
                    "employment_income": {y: 60_000},
                    "employer_pension_contributions": {y: 41_035},
                }
            },
            "benunits": {"b": {"members": ["a"]}},
            "households": {"h": {"members": ["a"]}},
        }
    )
    names = (
        "unused_pension_annual_allowance",
        "pension_annual_allowance_chargeable_amount",
        "pension_annual_allowance_tax",
    )
    out = {}
    for n in names:
        if n in s.tax_benefit_system.variables:
            out[n] = float(s.calculate(n, y)[0])
    raise SystemError(str(out))
