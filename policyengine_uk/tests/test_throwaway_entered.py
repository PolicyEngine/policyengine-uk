import numpy as np, pytest, inspect
from policyengine_uk import CountryTaxBenefitSystem, Simulation
SYSTEM = CountryTaxBenefitSystem()
KEYS = ("/income_tax/", "/national_insurance/", "/pensions/", "employment_benefits")
NAMES = sorted(
    n for n, v in SYSTEM.variables.items()
    if v.entity.key == "person" and v.value_type is float and not v.is_input_variable()
    and any(k in (inspect.getsourcefile(type(v)) or "") for k in KEYS)
)
P, S, D = "employment_income", "savings_interest_income", "dividend_income"
SSP, ESA = "statutory_sick_pay", "esa_contrib_reported"
CHILDREN = [
    {P: 5_000, S: 14_000, SSP: 1_500, ESA: 3_000},
    {P: 14_000, S: 3_000, SSP: 1_500},
    {P: 11_000, D: 4_000, ESA: 3_000},
    {P: 6_000, "property_income": 9_000, SSP: 2_000},
    {S: 20_000, ESA: 4_000},
    {P: 1_000, S: 16_000, SSP: 2_000, "personal_pension_contributions": 4_000},
    {P: 20_000, "self_employment_income": 9_000, SSP: 900, "trading_loss": 0},
    {"private_pension_income": 13_000, "property_income": 3_000, ESA: 2_000, D: 900, S: 6_000},
]
def build(year):
    people, bu, hh = {}, {}, {}
    for i, c in enumerate(CHILDREN):
        ns = [f"s{i}", f"c{i}"]
        people[ns[0]] = {"age": 40, "is_parent": True, "current_education": "TERTIARY"}
        people[ns[1]] = {"age": 17, "current_education": "UPPER_SECONDARY", **c}
        bu[f"b{i}"] = {"members": ns}
        hh[f"h{i}"] = {"members": ns, "region": {year: "LONDON"}}
    people = {k: {n: {year: x} for n, x in v.items()} for k, v in people.items()}
    return Simulation(situation={"people": people, "benunits": bu, "households": hh})
BASE = {y: build(y) for y in (2026, 2028)}
WANT = {y: np.asarray(s.calculate("student_support_child_net_income", y))[1::2].copy() for y, s in BASE.items()}
def test_show():
    assert False, f"SHOW {[(y, w.round(2).tolist()) for y, w in WANT.items()]}"
@pytest.mark.parametrize("year", [2026, 2028])
@pytest.mark.parametrize("name", NAMES)
def test_entered(name, year):
    value = np.asarray(BASE[year].calculate(name, year))
    s = build(year)
    s.set_input(name, year, value)
    got = np.asarray(s.calculate("student_support_child_net_income", year))[1::2]
    move = (got - WANT[year]).round(2)
    assert np.abs(move).max() < 0.02, f"MOVED {name} {year} {move.tolist()}"
