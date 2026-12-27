"""Throwaway: how deep the calculation nests."""
import sys, time
import pytest
from policyengine_uk import Simulation

RATE = {"gov.hmrc.income_tax.rates.uk[0].rate": {"2026-01-01.2026-12-31": 0.25}}
CUT = {"gov.contrib.cec.state_pension_increase": -0.1}
G = dict(property_income=5000.0, property_rental_income=5000.0, property_finance_costs=3000.0, gift_aid=1500.0)
HOMES = {
    "pens": ("LONDON", True, [dict(age=71, property_income=898.79, property_rental_income=898.79, property_finance_costs=646.94, gift_aid=900.0),
                              dict(age=70, personal_pension_contributions=391.87, gift_aid=600.0)]),
    "work": ("LONDON", True, [dict(age=45, employment_income=9000.0, personal_pension_contributions=2000.0, **G),
                              dict(age=44, employment_income=14000.0, personal_pension_contributions=1000.0, gift_aid=900.0), dict(age=5), dict(age=1)]),
    "scot": ("SCOTLAND", True, [dict(age=45, employment_income=12000.0, personal_pension_contributions=2000.0, care_hours=40.0, **G),
                                dict(age=44, self_employment_income=13500.0, personal_pension_contributions=1000.0, gift_aid=900.0, capital_gains=9000.0), dict(age=5)]),
    "sp": ("WALES", True, [dict(age=75, state_pension_reported=9000.0, private_pension_income=3000.0, personal_pension_contributions=1000.0, **G),
                           dict(age=72, state_pension_reported=6000.0, private_pension_income=6000.0, personal_pension_contributions=500.0, gift_aid=700.0)]),
}


def build(names, reform):
    year = 2026
    facts = sorted({k for n in names for d in HOMES[n][2] for k in d})
    people, units, places = {}, {}, {}
    for n in names:
        region, married, members = HOMES[n]
        ids = []
        for i, d in enumerate(members):
            ids.append(f"{n}{i}")
            people[ids[-1]] = {k: {year: float(d.get(k, 0))} for k in facts}
        units[n] = dict(members=ids, is_married={year: married})
        places[n] = dict(members=ids, region={year: region}, rent={year: 7000.0}, council_tax={year: 1400.0}, tenure_type={year: "RENT_FROM_COUNCIL"})
    return Simulation(situation=dict(people=people, benunits=units, households=places), reform=reform)


CASES = [([n], r, v) for n in HOMES for r in (None, "rate") for v in ("household_net_income",)] + [
    (list(HOMES), r, v) for r in (None, "rate", "cut") for v in ("income_tax", "household_net_income", "gov_balance")]


@pytest.mark.parametrize("case", range(len(CASES)))
def test_depth(case, monkeypatch):
    names, reform, variable = CASES[case]
    here = 0
    f = sys._getframe()
    while f: here += 1; f = f.f_back
    peak = [0, ""]
    original = Simulation.calculate

    def spy(self, name, *a, **k):
        n, f = 0, sys._getframe()
        while f: n += 1; f = f.f_back
        if n > peak[0]: peak[:] = [n, f"{name}@{self.branch_name}"]
        return original(self, name, *a, **k)

    monkeypatch.setattr(Simulation, "calculate", spy)
    t = time.time()
    try:
        out = [round(float(x), 2) for x in build(names, dict(rate=RATE, cut=CUT).get(reform)).calculate(variable, 2026)]
    except RecursionError as e:
        out = "RecursionError"
    pytest.fail(f"DEP|{'+'.join(names)}|{reform}|{variable}|base {here}|peak {peak[0] - here}|{peak[1]}|{time.time() - t:.0f}s|{out}", pytrace=False)


def test_supplement():
    y = 2026
    p = {f"p{i}": {"age": {y: 72}, "state_pension": {y: 5000}, "carers_allowance_supplement": {y: 600}, "gift_aid": {y: g}} for i, g in enumerate((0, 8000))}
    s = Simulation(situation=dict(people=p, benunits={f"b{i}": {"members": [f"p{i}"]} for i in range(2)}, households={f"h{i}": {"members": [f"p{i}"], "region": {y: "SCOTLAND"}} for i in range(2)}))
    out = {v: [round(float(x), 2) for x in s.calculate(v, y)] for v in ("legacy_means_test_deducted_income_tax", "gift_aid_charge", "taxable_social_security_income", "pension_credit")}
    pytest.fail(f"SUP|{out}", pytrace=False)
