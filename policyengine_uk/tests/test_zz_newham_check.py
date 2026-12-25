import numpy as np
import pytest
from policyengine_uk import Simulation

V = "council_tax_reduction_local_working_age_child_amounts"
CLAIM = {"would_claim_council_tax_reduction": True}
RENT = {**CLAIM, "liable_for_share_of_household_rent": True}


def situation(year, homes):
    """Each home: (council, household extras, [(unit inputs, [person inputs])])."""
    people, units, houses = {}, {}, {}
    y = lambda d: {k: {year: v} for k, v in d.items()}
    for h, (council, extra, families) in enumerate(homes):
        everyone = []
        for f, (unit, members) in enumerate(families):
            names = [f"h{h}f{f}p{i}" for i in range(len(members))]
            for i, (n, m) in enumerate(zip(names, members)):
                people[n] = y({**m, "is_household_head": f == 0 and i == 0})
            units[f"h{h}f{f}"] = {"members": names, **y(unit)}
            everyone += names
        house = {"region": "LONDON", "local_authority": council, "tenure_type": "RENT_PRIVATELY",
                 "council_tax": 1800.0, "savings": 0.0, **extra}
        houses[f"h{h}"] = {"members": everyone, **y(house)}
    return {"people": people, "benunits": units, "households": houses}


def sim(year, homes, zero=False, reform=None):
    s = Simulation(situation=situation(year, homes), reform=reform)
    if zero:
        s.set_input(V, year, np.zeros(sum(len(h[2]) for h in homes)))
    return s


def get(s, v, year):
    return np.round(np.asarray(s.calculate(v, year), dtype=float), 2).tolist()


def review(student={}, child=True, single_uc=True, council="NEWHAM", students=1, **extra):
    st = [{"age": 40, "in_HE": True, "private_pension_income": 7000.0, **student}]
    st += [{"age": 40, "in_HE": True, **student}] * (students - 1)
    st += [{"age": 6}] if child else []
    return (council, extra, [
        ({**CLAIM, "would_claim_uc": False}, [{"age": 75}]),
        ({**RENT, "would_claim_uc": False}, st),
        ({**RENT, "would_claim_uc": single_uc}, [{"age": 25}]),
    ])


def interests():
    c, e, f = review()
    t = {"council_tax_resident_interest": "NON_INFERIOR_LEASEHOLDER"}
    cat = ["NOT_DISREGARDED", "STUDENTS_ETC", "NOT_DISREGARDED"]
    f = [(u, [{**m, **({**t, "council_tax_liability_disregard_category": k} if m["age"] > 18 else {})} for m in ms])
         for (u, ms), k in zip(f, cat)]
    return (c, e, f)


def lone(council, income, year_bill=2000.0, **extra):
    return (council, {"council_tax": year_bill, "tenure_type": "OWNED_OUTRIGHT", **extra},
            [({**CLAIM, "would_claim_uc": False}, [{"age": 40, **income}, {"age": 7}])])


def test_report():
    out = []
    def show(name, year, homes, **k):
        try:
            s = sim(year, homes, **k)
            out.append(f"{name} {year}: ctb {get(s, 'council_tax_benefit', year)} home {get(s, 'council_tax_reduction', year)} aa {get(s, 'council_tax_reduction_applicable_amount', year)}")
        except Exception as e:
            out.append(f"{name} {year}: {type(e).__name__} {str(e)[:150]}")
    for year in (2015, 2016, 2019, 2022, 2024, 2025, 2026, 2030):
        show("review", year, [review()])
    show("no child", 2025, [review(child=False)])
    show("single no UC", 2025, [review(single_uc=False)])
    show("interests", 2025, [interests()])
    show("student couple", 2025, [review(students=2)])
    show("student couple no child", 2025, [review(students=2, child=False)])
    for c in ("MERTON", "WESTMINSTER", "KINGSTON_UPON_THAMES", "CAMDEN"):
        show(c, 2025, [review(council=c)])
    show("not a student", 2025, [review(student={"in_HE": False})])
    show("two homes", 2025, [review(council="MERTON"), review(), review(child=False)])
    show("worker", 2026, [lone("MERTON", {"employment_income": 12000.0, "hours_worked": 624.0})])
    for x in (9188.91, 9188.92, 9188.93, 0.0, -500.0, 19188.92, 17188.92):
        show(f"pension {x}", 2025, [lone("MERTON", {"private_pension_income": x}), lone("NEWHAM", {"private_pension_income": x})])
    show("loss", 2025, [lone("MERTON", {"self_employment_income": -3000.0}), lone("NEWHAM", {"self_employment_income": -3000.0})])
    pytest.fail("\n".join(out))
