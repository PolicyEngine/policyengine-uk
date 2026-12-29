import pytest
from policyengine_uk import Simulation

Y = 2026
HOMES = {
    "3936 P1 grandmother reports": ([dict(age=68, employment_income=15000, child_benefit_reported=1406.60), dict(age=35, employment_income=20000, is_parent=True), dict(age=36, employment_income=90000), dict(age=1)], dict(is_married=True), {}),
    "3936 P1 twin, parent reports": ([dict(age=68, employment_income=15000), dict(age=35, employment_income=20000, is_parent=True, child_benefit_reported=1406.60), dict(age=36, employment_income=90000), dict(age=1)], dict(is_married=True), {}),
    "3936 P1b husband of 56 reports": ([dict(age=56, employment_income=20000, child_benefit_reported=1406.60), dict(age=35, is_parent=True), dict(age=24, employment_income=91000), dict(age=1)], dict(is_married=True), {}),
    "3936 P2 last year's roles": ([dict(age=45, employment_income=30000, is_claimant_or_partner={2025: True}), dict(age=43, employment_income=20000, is_claimant_or_partner={2025: True}), dict(age=24, employment_income=91000, is_claimant_or_partner={2025: False}), dict(age=8, is_claimant_or_partner={2025: False})], {}, {}),
    "3936 P2 without roles": ([dict(age=45, employment_income=30000), dict(age=43, employment_income=20000), dict(age=24, employment_income=91000), dict(age=8)], {}, {}),
    "3930 P2 carer of 80": ([dict(age=80, state_pension_reported=3000, care_hours=35, state_pension_increase_in_payment=300)], {}, {}),
    "3930 P2 carer without the input": ([dict(age=80, state_pension_reported=3000, care_hours=35)], {}, {}),
    "3930 P2 partner -1 for 2026": ([dict(age=70, state_pension_reported={2025: 9000}, state_pension_increase_in_payment={2025: 520}), dict(age=70, state_pension_reported={2025: 3000}, state_pension_increase_in_payment={2026: -1})], {}, {}),
}


def test_readers():
    out = []
    for name, (people, unit, home) in HOMES.items():
        try:
            by = lambda v: v if isinstance(v, dict) else {Y: v}
            known = Simulation(situation={"people": {"x": {"age": {Y: 30}}}}).tax_benefit_system.variables
            ps = {f"p{i}": {k: by(v) for k, v in p.items() if k in known} for i, p in enumerate(people)}
            s = Simulation(situation={"people": ps, "benunits": {"b": {"members": list(ps), **{k: by(v) for k, v in unit.items()}}}, "households": {"h": {"members": list(ps), "region": {Y: "LONDON"}}}})
            got = {v: [round(float(x), 2) for x in s.calculate(v, Y)] for v in ("CB_HITC", "child_benefit", "state_pension", "carers_allowance")}
        except Exception as e:
            got = f"STOP {type(e).__name__} {str(e)[:120]}"
        out.append(f"MEASURED|{name}|{got}")
    pytest.fail("\n".join(out))
