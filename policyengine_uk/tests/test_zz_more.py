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
    P = "statutory_maternity_pay"
    facts = {P + "_average_weekly_earnings": 130, P + "_continuous_employment": True,
             P + "_earnings_related_weeks": 6, P + "_later_weeks": 33, P + "_qualifying_year": 2025}
    for extra in (facts, {P: 4563}):
        for more in ({}, {"iidb": 100}):
            lines.append(["smp", len(extra), more, run({"p1": {**lone, **extra, **more}, "c1": {"age": 3}}, [2025],
                IS + [P + "_received", "income_support_applicable_income"])])
    lines.append(["smp26", run({"p1": {**lone, P: 2600, "iidb": 1040}, "c1": {"age": 3}}, [2024], IS)])
    owner = {"tenure_type": "OWNED_WITH_MORTGAGE", "mortgage_debt": 200_000}
    S = "support_for_mortgage_interest_"
    debt = {S + "loan_capital": 200_000, S + "months_on_benefit": 12}
    for y in (2024, 2025):
        for i in (0, 4000, 5000, 12500):
            lines.append(["owner", y, i, run({"p1": {**lone, "iidb": i}, "c1": {"age": 3}}, [y], IS + [S + "loan"], owner, debt)])
    pytest.fail("start\n" + "\n".join("MM " + str(x) for x in lines), pytrace=False)
