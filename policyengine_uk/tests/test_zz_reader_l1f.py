"""Throwaway for #3635: drawn single families with explicit members, and with the lists left out. Always fails with counts."""
import numpy as np
import pytest

from policyengine_uk import Simulation

V = ["household_net_income", "universal_credit", "housing_benefit", "child_benefit", "income_tax", "benunit_weight", "household_weight"]
REFORM = {"gov.hmrc.income_tax.allowances.personal_allowance.amount": {"2013-01-01.2040-12-31": 5000}}


def results(situation, year, reform):
    sim = Simulation(situation=situation, reform=reform)
    out = [sim.populations["benunit"].nb_persons().tolist(), sim.populations["household"].nb_persons().tolist()]
    for v in V:
        x = np.asarray(sim.calculate(v, year)).astype(float)
        out.append([round(float(x.sum()), 2)])
    return out


@pytest.mark.parametrize("part", range(4))
def test_fill(part):
    rng = np.random.default_rng(100 + part)
    same = 0
    rows = []
    for i in range(14):
        year = int(rng.choice([2015, 2018, 2021, 2023, 2025, 2026, 2029]))
        couple = bool(rng.random() < 0.5)
        people = {"a": {"age": {year: int(rng.choice([18, 30, 45, 67, 82]))}, "employment_income": {year: float(rng.choice([0, 9000, 30000]))}}}
        if couple:
            people["b"] = {"age": {year: int(rng.choice([18, 30, 45, 67]))}, "self_employment_income": {year: float(rng.choice([0, -500, 12000]))}}
        for c in range(int(rng.integers(0, 4))):
            people[f"c{c}"] = {"age": {year: int(rng.choice([0, 3, 9, 16, 17]))}}
        unit = {"would_claim_uc": {year: bool(rng.random() < 0.7)}}
        if couple:
            unit.update({"is_couple": {year: True}} if rng.random() < 0.5 else {"relation_type": {year: "COUPLE"}})
        home = {"region": {year: str(rng.choice(["LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]))}, "rent": {year: 7200}, "council_tax": {year: 1500}}
        reform = REFORM if rng.random() < 0.3 else None
        got = []
        for names in (list(people), list(people)[::-1]):
            p = {m: people[m] for m in names}
            got.append(results({"people": p, "benunits": {"f": {"members": names, **unit}}, "households": {"h": {"members": names, **home}}}, year, reform))
            got.append(results({"people": p, "benunits": {"f": unit}, "households": {"h": home}}, year, reform))
        ok = got[0] == got[1] and got[2] == got[3]
        same += ok
        if not ok or got[0] != got[2]:
            rows.append(f"FILL {part}.{i} {year} {list(people)} filled={ok} orders={got[0] == got[2]} {got}")
    pytest.fail(f"FILLED {part}: {same} of 14 the same as explicit\n" + "\n".join(rows), pytrace=False)
