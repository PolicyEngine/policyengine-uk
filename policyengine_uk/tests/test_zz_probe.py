import pytest

from policyengine_uk import Simulation

ROWS = []


def run(name, year, people, unit, home, reform=None, extra=()):
    d = lambda x: {k: {year: v} for k, v in x.items()}
    try:
        s = Simulation(situation=dict(people={k: d(v) for k, v in people.items()}, benunits=dict(f=dict(members=list(people), **d(unit))), households=dict(h=dict(members=list(people), **d(home)))), reform=reform)
        ROWS.append(f"{name}: " + " ".join(f"{v}={s.calculate(v, year).tolist() if v == 'wales_childcare_offer_parent_condition' else round(float(s.calculate(v, year)[0]), 2)}" for v in ("housing_benefit_child_amounts", "housing_benefit_applicable_amount", "housing_benefit_applicable_income", "housing_benefit", "household_net_income", *extra)))
    except Exception as e:
        ROWS.append(f"{name}: !! {type(e).__name__} {str(e)[:200]}")


PLACES = dict(ENG=dict(region="SOUTH_EAST"), WAL=dict(region="WALES"), SCO=dict(region="SCOTLAND"), NI=dict(region="NORTHERN_IRELAND"))


def test_table():
    for y in range(2015, 2029):
        for n, pl in PLACES.items():
            if n in ("WAL", "SCO") and y not in (2017, 2025, 2026):
                continue
            home = dict(tenure_type="RENT_FROM_COUNCIL", rent=6000, council_tax=1800, savings=0, **pl)
            run(f"{y} {n} working", y, dict(p=dict(age=40, employment_income=19000, housing_benefit_reported=2000), c=dict(age=3)), dict(would_claim_uc=False), home)
            run(f"{y} {n} pension", y, dict(p=dict(age=72, state_pension=9000, private_pension_income=9000), c=dict(age=8)), dict(would_claim_uc=False), home)
    home = dict(tenure_type="RENT_FROM_COUNCIL", rent=6000, savings=0, region="SOUTH_EAST")
    run("worked", 2026, dict(p=dict(age=72, state_pension=12000, private_pension_income=5000), c=dict(age=8)), {}, home, extra=("pension_credit", "income_tax"))
    w = dict(tenure_type="RENT_FROM_COUNCIL", rent=6000, council_tax=1800, savings=0, region="WALES")
    for k in ({}, dict(housing_benefit_child_amounts=0)):
        run(f"welsh {k}", 2026, dict(p=dict(age=40, employment_income=15000, maintenance_income=82500, housing_benefit_reported=2000), c=dict(age=3)), dict(would_claim_uc=False, **k), w, extra=("wales_childcare_offer", "wales_childcare_offer_parent_condition"))
    q = "gov.dwp.housing_benefit.allowances.all_children_included."
    for sw in ("great_britain.working_age", "northern_ireland.working_age", "great_britain.pension_age", "northern_ireland.pension_age"):
        for n in ("ENG", "NI"):
            for a in (40, 72):
                run(f"2022 {sw} {n} {a}", 2022, dict(p=dict(age=a, housing_benefit_reported=2000), c=dict(age=3)), dict(would_claim_uc=False), dict(tenure_type="RENT_FROM_COUNCIL", rent=6000, council_tax=1800, savings=0, **PLACES[n]), reform={q + sw: {"2022-01-01.2022-12-31": True}})
    pytest.fail("\n".join(ROWS), pytrace=False)
