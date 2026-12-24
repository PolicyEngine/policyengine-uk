import itertools
import numpy as np
import pytest
from policyengine_uk import Simulation

# hours, yearly pay, can be the claimant
WORK = [(0, 0, True), (15, 5_200, True), (20, 10_400, False), (30, 15_600, False)]
OUT = [None, (0, True), (0, False), (2, True), (1, True)]


def one(people, unit, year, region="NORTH_EAST", reform=None):
    m = list(people)
    s = Simulation(situation=dict(people={k: {a: {year: b} for a, b in v.items()} for k, v in people.items()},
        benunits={"u": dict(members=m, **{a: {year: b} for a, b in unit.items()})},
        households={"h": dict(members=m, region={year: region})}), reform=reform)
    return [round(float(s.calculate(v, year)[0]), 2) for v in ("cold_weather_payment", "winter_heating_payment", "pension_credit", "claimant_or_partner_esa_income")]


P = lambda age, cp=True, **k: dict(age=age, is_claimant_or_partner=cp, **k)
NO, UC = dict(would_claim_uc=False), dict(would_claim_uc=True)
HOLD = {"gov.contrib.policyengine.disable_simulated_benefits": True}
A = P(45, esa_income_reported=4_000, esa_includes_support_component=True)
B = P(42, esa_income_reported=1_200, esa_includes_support_component=False)
A0 = P(45, esa_income_reported=4_000, esa_includes_support_component=False)
W = P(42, esa_income_reported=1_200, esa_includes_support_component=True, weekly_hours=20, employment_income=10_400)
KID = P(25, False, esa_income_reported=4_000, esa_includes_support_component=True)


@pytest.mark.parametrize("people, unit, year, region, reform, cwp, whp", [
    (dict(a=P(55), c=P(25, False, esa_income_reported=-5)), NO, 2025, "NORTH_EAST", None, 0, 0),
    (dict(a=P(90), c=P(67, False, esa_income_reported=4_000)), NO, 2025, "NORTH_EAST", None, 25, 0),
    (dict(a=A, b=B), UC, 2025, "SCOTLAND", HOLD, 0, 59.75),
    (dict(a=A0, b=W), UC, 2025, "SCOTLAND", HOLD, 0, 0),
    (dict(a=A0, b=W), UC, 2025, "NORTH_EAST", HOLD, 0, 0),
    (dict(a=A0, b=W), NO, 2025, "SCOTLAND", None, 0, 0),
    (dict(a=A, b=B), dict(claimant_or_partner_esa_income=5_200, universal_credit=0, **UC), 2023, "SCOTLAND", None, 0, 55.05),
    (dict(a=P(55), c=KID), NO, 2025, "NORTH_EAST", {"gov.dwp.ESA.income.capital.limit": -1}, 0, 0),
    (dict(a=P(80), b=P(75), c=KID), UC, 2024, "WALES", None, 1.5, 0),
])
def test_ones(people, unit, year, region, reform, cwp, whp):
    assert one(people, unit, year, region, reform)[:2] == [cwp, whp]
