import pytest
from policyengine_uk import Simulation
Y = 2015
HOMES = {
    "tenant of 70": ([dict(age=70, employment_income=8000, employment_income_tax_paid=880, state_pension=7000, dividend_income=4500, part_2_capital_income=4500, part_2_capital_value=60000, would_claim_pc=False)], dict(would_claim_uc=False, would_claim_housing_benefit=True), dict(tenure_type="RENT_FROM_COUNCIL", rent=10400)),
    "tenant of 70 without dividends": ([dict(age=70, employment_income=8000, employment_income_tax_paid=880, state_pension=7000, would_claim_pc=False)], dict(would_claim_uc=False, would_claim_housing_benefit=True), dict(tenure_type="RENT_FROM_COUNCIL", rent=10400)),
}
def test_dividends():
    out = []
    v = Simulation(situation={"people": {"x": {"age": {Y: 30}}}}).tax_benefit_system.variables
    for name, (people, unit, home) in HOMES.items():
        ps = {f"p{i}": dict(p) for i, p in enumerate(people)}; unit = dict(unit)
        for p in ps.values():
            for k in list(p):
                if v[k].entity.key == "benunit": unit[k] = p.pop(k)
        try:
            s = Simulation(situation={"people": {i: {k: {Y: x} for k, x in p.items()} for i, p in ps.items()}, "benunits": {"b": {"members": list(ps), **{k: {Y: x} for k, x in unit.items()}}}, "households": {"h": {"members": list(ps), "region": {Y: "LONDON"}, **{k: {Y: x} for k, x in home.items()}}}})
            got = {n: [round(float(x), 2) for x in s.calculate(n, Y)] for n in ("housing_benefit", "income_tax", "housing_benefit_applicable_income")}
        except Exception as e:
            got = f"STOP {type(e).__name__} {str(e)[:200]}"
        out.append(f"MEASURED|{name}|{got}")
    pytest.fail("\n".join(out))
