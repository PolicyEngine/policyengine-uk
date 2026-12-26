import pytest
from policyengine_uk import Simulation
from policyengine_uk.system import system

HAS = "war_widows_supplementary_pension" in system.variables
OUT = ["income_support_applicable_amount", "income_support_applicable_income", "income_support", "disability_premium",
       "housing_benefit", "council_tax_reduction", "household_net_income"]


def run(people, year=2024, inyear=None, hh=None, bu=None, reform=None, fams=None):
    iy = inyear or year
    ppl = {}
    for n, p in people.items():
        q = {k: ({iy: v} if not isinstance(v, dict) else v) for k, v in p.items()}
        if not HAS:
            q.pop("war_widows_supplementary_pension", None)
        ppl[n] = q
    fams = fams or {"f": list(people)}
    b = {f: {"members": m, "would_claim_IS": {iy: True, year: True}, "would_claim_uc": {iy: False, year: False}, **{k: {iy: v} for k, v in (bu or {}).items()}} for f, m in fams.items()}
    h = {"h": {"members": list(people), **{k: {iy: v, year: v} for k, v in (hh or {}).items()}}}
    try:
        s = Simulation(situation={"people": ppl, "benunits": b, "households": h}, reform=reform)
        return " ".join(f"{v[:28]}={[round(float(x), 2) for x in s.calculate(v, year)]}" for v in OUT)
    except Exception as e:
        return "ERR " + repr(e)[:250]


def par(**k):
    return {"age": 35, "is_parent": True, "income_support_reported": 4706, **k}


KID = {"age": 3}


def test_probe():
    L = []
    sup = {"war_widows_pension_reported": 8419.84, "war_widows_supplementary_pension": 6199.96}
    A = lambda n, *a, **k: L.append(f"## {n}: " + run(*a, **k))
    car = {"age": 35, "care_hours": 35, "would_claim_carers_allowance": False, "income_support_reported": 4706}
    A("widow same year", {"a": {**car, **sup}})
    A("widow entered 2023 read 2024", {"a": {**{k: {2023: v, 2024: v} for k, v in car.items()}, **{k: {2023: v} for k, v in sup.items()}}})
    A("widow entered 2024 read 2025", {"a": {**{k: {2024: v, 2025: v} for k, v in car.items()}, **{k: {2024: v} for k, v in sup.items()}}}, year=2025)
    A("widow all entered 2024 only read 2025", {"a": {**car, **sup}}, year=2025, inyear=2024)
    A("supp entered but pension zero", {"a": {**car, "war_widows_supplementary_pension": 6199.96}})
    A("supp > pension", {"a": {**car, "war_widows_pension_reported": 1000, "war_widows_supplementary_pension": 6199.96, "private_pension_income": 1500}})
    A("supp NI", {"a": {**car, **sup}}, hh={"region": "NORTHERN_IRELAND"})
    for y in (2010, 2012, 2013, 2014, 2015, 2016):
        A(f"lone parent WPA+afcs {y}", {"a": par(widowed_parents_allowance_reported=1000, afcs_reported=1000), "k": KID}, year=y)
    for reg in ("UNKNOWN", "WALES", "SCOTLAND", "NORTHERN_IRELAND"):
        A(f"iidb 3000 {reg}", {"a": par(iidb_reported=3000), "k": KID}, hh={"region": reg})
    A("SDA partner 70, carer claimant 58", {"a": {"age": 58, "care_hours": 35, "would_claim_carers_allowance": False, "income_support_reported": 5000}, "b": {"age": 70, "sda_reported": 5000}}, bu={"would_claim_pc": False})
    A("SDA carer who claims CA", {"a": {**car, "would_claim_carers_allowance": True, "sda_reported": 5000}})
    A("SDA + DLA carer", {"a": {**car, "sda_reported": 5000, "dla_sc_category": "HIGHER"}})
    A("SDA renter lone parent", {"a": par(sda_reported=5000), "k": KID}, hh={"rent": 6000, "tenure_type": "RENT_FROM_COUNCIL"})
    A("MA renter lone parent", {"a": par(maternity_allowance_reported=5000), "k": KID}, hh={"rent": 6000, "tenure_type": "RENT_FROM_COUNCIL"})
    A("two families", {"a": par(iidb_reported=3000), "k": KID, "b": par(age=24, afcs_reported=2000), "m": {"age": 1}}, fams={"f": ["a", "k"], "g": ["b", "m"]})
    A("17yo own MA lone parent", {"a": par(), "k": {"age": 17, "maternity_allowance_reported": 3000}, "j": KID})
    A("couple both SDA", {"a": {**car, "sda_reported": 5000}, "b": {"age": 40, "sda_reported": 5000}})
    A("private pension + afcs", {"a": {**car, "private_pension_income": 2000, "afcs_reported": 1500}})
    A("premium reform", {"a": par(sda_reported=5000), "k": KID}, reform={"gov.dwp.disability_premia.disability_single": {"2024": 0}})
    A("basic income reform", {"a": par(afcs_reported=1500), "k": KID}, reform={"gov.contrib.ubi_center.basic_income.amount.flat": {"2024": 500}, "gov.contrib.ubi_center.basic_income.interactions.include_in_means_tests": {"2024": True}})
    for l in L:
        for i in range(0, len(l), 390):
            print(l[i:i + 390])
    pytest.fail("table")
