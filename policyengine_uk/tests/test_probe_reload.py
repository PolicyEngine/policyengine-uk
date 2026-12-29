import pytest
from policyengine_uk import Simulation

YEARS = (2026, 2029)


def both(value):
    return {year: value for year in YEARS}


def family(neighbour=True):
    people = {
        "parent": {"age": {2026: 40, 2029: 43}, "employment_income": both(20_000)},
        "teen": {"age": {2026: 15, 2029: 18}},
    }
    benunits = {"b1": {"members": ["parent", "teen"]}}
    households = {"h1": {"members": ["parent", "teen"], "region": both("LONDON")}}
    if neighbour:
        people["nb"] = {"age": {2026: 22, 2029: 25}, "current_education": {2026: "TERTIARY"}}
        benunits["b2"] = {"members": ["nb"]}
        households["h2"] = {"members": ["nb"], "region": both("LONDON")}
    return {"people": people, "benunits": benunits, "households": households}


def lines(label, simulation, out):
    for year in YEARS:
        for name in ("current_education", "child_benefit", "household_net_income"):
            value = simulation.calculate(name, year)
            value = getattr(value, "values", value)
            if hasattr(value, "decode_to_str"):
                value = value.decode_to_str()
            out.append(f"MEASURED|{label}|{year}|{name}|{list(value)}")


def test_reload():
    out = []
    for label, neighbour in (("alone", False), ("beside", True)):
        lines(label, Simulation(situation=family(neighbour)), out)
        try:
            frame = Simulation(situation=family(neighbour)).to_input_dataframe()
            columns = [c for c in frame.columns if "education" in c]
            out.append(f"MEASURED|{label}|columns|{columns}")
            lines(label + " reloaded", Simulation(dataset=frame), out)
        except Exception as error:
            out.append(f"MEASURED|{label} reloaded|ERROR|{type(error).__name__}: {str(error)[:300]}")
    pytest.fail("\n".join(out))


def test_penny():
    out = []
    a = {
        "age": {2024: 40}, "employment_income": {2024: 139_127.12}, "hours_worked": {2024: 1_600},
        "employee_pension_contributions": {2024: 65_536.05},
        "personal_pension_contributions": {2024: 65_536.05},
        "working_tax_credit_reported": {2024: 1_000},
    }
    b = {"age": {2024: 40}, "pension_contributions": {2024: 500}}
    for label, names in (("alone", "a"), ("beside", "ab")):
        simulation = Simulation(situation={
            "people": {n: {"a": a, "b": b}[n] for n in names},
            "benunits": {"f" + n: {"members": [n], "would_claim_uc": {2024: False}} for n in names},
            "households": {"h" + n: {"members": [n], "region": {2024: "LONDON"}} for n in names},
        })
        for name in ("pension_contributions", "tax_credits_current_year_income", "working_tax_credit", "household_benefits"):
            out.append(f"MEASURED|{label}|{name}|{[float(v) for v in simulation.calculate(name, 2024)]}")
    pytest.fail("\n".join(out))
