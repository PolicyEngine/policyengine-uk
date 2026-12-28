"""A throwaway look at made-up homes. It ends red on purpose, to print its table."""

import pytest


def test_more():
    from policyengine_uk import Simulation
    from policyengine_uk.system import system

    def run(people, years, out, home=None, family=None):
        y = years[0]
        for p in people.values():
            for k in [k for k in p if k not in system.variables]:
                del p[k]
        units = {n[-1]: [] for n in people}
        for n in people:
            units[n[-1]].append(n)
        claims = {"would_claim_IS": True, "would_claim_uc": False, "would_claim_pc": False}
        sim = Simulation(
            situation={
                "people": {n: {k: {y: v} for k, v in p.items()} for n, p in people.items()},
                "benunits": {
                    u: {"members": m, **{k: {y: v} for k, v in {**claims, **(family or {})}.items()}}
                    for u, m in units.items()
                },
                "households": {
                    u: {"members": m, **{k: {y: v} for k, v in (home or {}).items()}}
                    for u, m in units.items()
                },
            }
        )
        return [[round(float(x), 2) for x in sim.calculate(v, yy)] for v in out for yy in years]

    lone = {"age": 35, "income_support_reported": 4706}
    IS = ["income_support"]
    lines = []
    wwp = {"war_widows_pension_reported": 161.92 * 52, "war_widows_supplementary_pension": 119.23 * 52}
    lines.append(["uprating", run({"p1": {**lone, **wwp}, "c1": {"age": 3}}, [2024, 2025], IS)])
    both = {"p1": {**lone, "sda": 1000}, "c1": {"age": 3}, "p2": {**lone, "sda_reported": 1}, "c2": {"age": 3}}
    lines.append(["two families", run(both, [2024], IS)])
    owner = {"tenure_type": "OWNED_WITH_MORTGAGE", "mortgage_debt": 200_000}
    debt = {"support_for_mortgage_interest_loan_capital": 200_000,
            "support_for_mortgage_interest_months_on_benefit": 12}
    for extra in ({}, {"iidb": 5000}, {"iidb": 1000}):
        lines.append(["owner", extra, run({"p1": {**lone, **extra}, "c1": {"age": 3}}, [2025],
                     IS + ["support_for_mortgage_interest_loan"], owner, debt)])
    # Maternity pay worked out from facts, beside injuries benefit.
    facts = {"statutory_maternity_pay_average_weekly_earnings": 30,
             "statutory_maternity_pay_continuous_employment": True,
             "statutory_maternity_pay_weeks": 39}
    facts["statutory_maternity_pay_average_weekly_earnings"] = 125
    for extra in ({}, {"iidb": 500}, {"iidb": 500, "statutory_maternity_pay": 1000}):
        lines.append(["smp", extra, run({"p1": {**lone, **facts, **extra}, "c1": {"age": 3}}, [2024],
                     IS + ["statutory_maternity_pay_received", "income_support_applicable_income"])])
    for y in (2024, 2025):
        for extra in ({}, {"iidb": 1000}, {"iidb": 1000, "private_pension_income": 8300}):
            p = {"p1": {**lone, "care_hours": 35, **extra}}
            for name in (None, "carers_allowance_supplement", "scottish_carer_supplement"):
                q = {"p1": {**p["p1"], **({name: 400} if name else {})}}
                lines.append([y, extra, name, run(q, [y], ["income_support", "income_support_applicable_income",
                    "carers_allowance_supplement", "scottish_carer_supplement", "social_security_income", "income_tax"],
                    {"region": "SCOTLAND"})])
    pytest.fail("start\n" + "\n".join("MM " + str(x) for x in lines), pytrace=False)
