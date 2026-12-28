"""A look at a few more cases: a removed basic band, years before 2015 and other people."""
import numpy as np
import pytest

from policyengine_uk import Simulation

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
R = "gov.hmrc.income_tax.rates."
S = "scotland.rates"
READERS = ["income_tax", "carers_allowance_earnings", "esa_exempt_work_earnings", "pension_credit_self_employment_deductions", "council_tax_reduction_scotland_self_employment_deductions",
           "council_tax_reduction_working_age_person_earned_income", "marriage_allowance_appropriate_percentage", "uc_income_tax_on_earnings", "household_net_income"]
PEOPLE = [{"employment_income": 44_000}, {"self_employment_income": 30_000.33}, {"employment_income": 14_000, "self_employment_income": 5_000}, {"property_income": 20_000}]


def run(y, regions, changes, married=False, people=PEOPLE):
    s = {"people": {}, "benunits": {}, "households": {}}
    for r in regions:
        for i, x in enumerate(people):
            k = f"{r}{i}"
            m = [k]
            s["people"][k] = {"age": {y: 45}, **{a: {y: b} for a, b in x.items()}}
            if married:
                m.append(k + "b")
                s["people"][k + "b"] = {"age": {y: 44}, "employment_income": {y: 3_000}, "would_claim_marriage_allowance": {y: True}}
                s["people"][k]["would_claim_marriage_allowance"] = {y: True}
            s["benunits"]["u" + k] = {"members": m, "is_married": {y: married}, "would_claim_uc": {y: False}}
            s["households"]["h" + k] = {"members": m, "region": {y: r}}
    sim = Simulation(situation=s)
    if changes:
        ps = sim.tax_benefit_system.parameters
        for path, value in changes.items():
            ps.get_child(R + path).update(period=str(y), value=value)
        sim.tax_benefit_system.reset_parameter_caches()
        sim.reset_calculations()
    return sim


def ask(y, regions, changes, v, **k):
    try:
        x = np.asarray(run(y, regions, changes, **k).calculate(v, y), dtype=float)
        return [round(float(a), 2) for a in x]
    except Exception as e:  # noqa: BLE001
        return f"STOP {type(e).__name__} {str(e)[:60]}"


REFORMS = {"no basic": {f"{S}[1].rate": None}, "no basic at all": {f"{S}[1].rate": None, f"{S}[1].threshold": None}}


@pytest.mark.parametrize("y", [2013, 2014, 2016, 2017, 2018, 2025])
def test_more(y):
    out = []
    for name, ch in ({"none": {}} if y < 2015 else REFORMS).items():
        for v in READERS:
            for m in (False, True) if v == "income_tax" else (False,):
                out.append(f"M {y} {name} {v} married {m}: SC {ask(y, ['SCOTLAND'], ch, v, married=m)} EN {ask(y, ['NORTH_EAST'], ch, v, married=m)}"[:390])
    if y > 2014:
        r = np.random.default_rng(y)
        many = [{"self_employment_income": round(float(a), 2)} for a in r.uniform(9_000, 160_000, 150)]
        for v in READERS[1:7]:
            both = np.asarray(run(y, ["SCOTLAND", "NORTH_EAST"], {}, people=many).calculate(v, y))
            for k, n in enumerate(["SCOTLAND", "NORTH_EAST"]):
                alone = np.asarray(run(y, [n], {}, people=many).calculate(v, y))
                gap = alone.astype(float) - both[150 * k : 150 * k + 150].astype(float)
                if (gap != 0).any():
                    out.append(f"W {y} {v} {n} moved {(gap != 0).sum()} worst {abs(gap).max():.4f}")
        out.append(f"W {y} done")
    pytest.fail("\n".join(["x"] + out), pytrace=False)
