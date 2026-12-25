"""A reader's throwaway cases. Not for merging."""

import pytest

from policyengine_uk import CountryTaxBenefitSystem, Simulation

KNOWN = CountryTaxBenefitSystem().variables


def one(people, year=2026, area="MERTON", bill=1500, uc=False, **ben):
    f = lambda d: {a: {year: b} for a, b in d.items() if a in KNOWN}
    sim = Simulation(situation=dict(
        people={k: f(v) for k, v in people.items()},
        benunits={"f": dict(members=list(people), would_claim_uc={year: uc}, would_claim_council_tax_reduction={year: True}, **f(ben))},
        households={"h": dict(members=list(people), region={year: "LONDON"}, local_authority={year: area}, council_tax={year: bill}, savings={year: 0})},
    ))
    return [round(float(sim.calculate(n, year)[0]), 2) for n in ("council_tax_reduction", "council_tax_reduction_applicable_income", "council_tax_reduction_applicable_amount", "council_tax_reduction_working_age_earnings_disregard")]


def test_cases():
    out = []
    P = dict(age=35, self_employment_income=2600, weekly_hours=16, private_pension_income=9900)
    k = lambda age, cost, **e: dict(age=age, childcare_expenses=cost, **e)
    E = "council_tax_reduction_eligible_childcare_expenses"
    out.append(("no care", one({"p": P, "c": k(16, 0)})))
    out.append(("care 500 on parent, child 16, nothing entered", one({"p": {**P, "childcare_expenses": 500}, "c": k(16, 0)})))
    out.append(("care 500 on parent, child 16 entry 0", one({"p": {**P, "childcare_expenses": 500}, "c": k(16, 0, **{E: 0})})))
    out.append(("care 500 on parent entry 0, child 16", one({"p": {**P, "childcare_expenses": 500, E: 0}, "c": k(16, 0)})))
    out.append(("care 500 on child 16 entry 0", one({"p": P, "c": k(16, 500, **{E: 0})})))
    N = dict(age=35, employment_income=10000, weekly_hours=16, private_pension_income=6000)
    for wtc, ctc in ((0, 0), (0, 3000), (6000, 0), (6000, 3000)):
        for cost in (0, 7800, 15600):
            out.append((f"Newham 2024 WTC {wtc} CTC {ctc} care {cost}", one({"p": N, "a": k(3, cost / 2), "b": k(5, cost / 2)}, 2024, "NEWHAM", 2000, working_tax_credit=wtc, child_tax_credit=ctc)))
    kd = dict(age=36, is_disabled_for_benefits=True)
    out.append(("PR worked home", one({"p": dict(age=35, employment_income=19000, weekly_hours=25), "c": k(3, 9000)})))
    for y in (2024, 2025, 2026):
        for a in ("MERTON", "NEWHAM", "KINGSTON_UPON_THAMES"):
            out.append((f"{y} {a[:3]} 9100/9101/one hour short", [one({"p": dict(age=35, employment_income=26000, weekly_hours=h), "c": k(3, c)}, y, a)[0:2] for h, c in ((16, 9100), (16, 9101), (15, 9100))]))
    pytest.fail("\n".join(f"CASE {a}: {b}" for a, b in out), pytrace=False)
