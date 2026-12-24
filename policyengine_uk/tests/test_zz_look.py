import itertools
import numpy as np
import pytest
from policyengine_uk import Simulation

# hours, yearly pay, can be the claimant
WORK = [(0, 0, True), (15, 5_200, True), (20, 10_400, False), (30, 15_600, False)]
OUT = [None, (0, True), (0, False), (2, True), (1, True)]


@pytest.mark.parametrize("year", [2021, 2023, 2025, 2026, 2027])
def test_grid(year):
    people, units, homes, want = {}, {}, {}, []
    y = lambda v: {year: v}
    saves = [False, True] if year >= 2026 else [False]
    n = 0
    for region, ra, rb, wa, wb, ga, gb, out, saved in itertools.product(
        ["NORTH_EAST", "SCOTLAND"], [0, 1_200], [0, 4_000], range(4), range(4),
        [False, True], [False, True], OUT, saves,
    ):
        if out is not None and wa == 1:
            continue
        ids = []
        for k, age, rep, w, grp in [("a", 45, ra, wa, ga), ("b", 42, rb, wb, gb)]:
            i = f"{k}{n}"; ids.append(i)
            people[i] = dict(age=y(age), is_claimant_or_partner=y(True), esa_income_reported=y(rep),
                esa_includes_support_component=y(grp), weekly_hours=y(WORK[w][0]), employment_income=y(WORK[w][1]),
                esa_income_appointee_saving=y(saved and k == "a"))
        if out is not None:
            i = f"c{n}"; ids.append(i)
            people[i] = dict(age=y(25), is_claimant_or_partner=y(False), esa_income_reported=y(3_000),
                esa_includes_support_component=y(out[1]), weekly_hours=y(WORK[out[0]][0]), employment_income=y(WORK[out[0]][1]),
                esa_income_appointee_saving=y(saved))
        units[f"u{n}"] = dict(members=ids, would_claim_uc=y(False))
        homes[f"h{n}"] = dict(members=ids, region=y(region), cold_weather_payment_periods=y(2))
        # by hand
        share_c = year < 2026 or (saved and ra > 0)
        cand = []
        for rep, me, other, grp in [(ra, wa, wb, ga), (rb, wb, wa, gb)]:
            if rep and WORK[me][2] and WORK[other][0] < 24:
                cand.append(grp)
        couple = bool(cand) and any(cand) and share_c
        own = out is not None and out[1] and WORK[out[0]][2] and (year < 2026 or saved)
        cwp = 50 * (int(couple) + int(own)) * (region != "SCOTLAND" or year <= 2021)
        whp = couple * (region == "SCOTLAND")
        want.append((cwp, whp, (region, ra, rb, wa, wb, ga, gb, out, saved)))
        n += 1
    s = Simulation(situation=dict(people=people, benunits=units, households=homes))
    c = s.calculate("cold_weather_payment", year); w = s.calculate("winter_heating_payment", year)
    wa_ = s.tax_benefit_system.parameters(f"{year}-04-30").gov.social_security_scotland.winter_heating_payment.amount
    pc = s.calculate("pension_credit", year); uc = s.calculate("universal_credit", year); i_s = s.calculate("income_support", year)
    b1 = [(want[i], float(c[i])) for i in range(n) if abs(c[i] - want[i][0]) > 0.01]
    b2 = [(want[i], float(w[i])) for i in range(n) if abs(w[i] - want[i][1] * wa_) > 0.01]
    raise AssertionError(f"LOOK {year} n={n} cwp bad {len(b1)} {b1[:2]} whp bad {len(b2)} {b2[:2]} wa {wa_} pc {pc.max()} uc {uc.max()} is {i_s.max()} sum {c.sum()} {w.sum()}")


def one(people, unit, year, region="NORTH_EAST", reform=None):
    m = list(people)
    s = Simulation(situation=dict(people={k: {a: {year: b} for a, b in v.items()} for k, v in people.items()},
        benunits={"u": dict(members=m, **{a: {year: b} for a, b in unit.items()})},
        households={"h": dict(members=m, region={year: region})}), reform=reform)
    return [round(float(s.calculate(v, year)[0]), 2) for v in ("cold_weather_payment", "winter_heating_payment", "pension_credit", "claimant_or_partner_esa_income")]


def test_ones():
    P = lambda age, cp=True, **k: dict(age=age, is_claimant_or_partner=cp, **k)
    no = dict(would_claim_uc=False); r = {}
    kid = P(25, False, esa_income_reported=4_000, esa_includes_support_component=True)
    r["rep1"] = one(dict(a=P(55), c=kid), no, 2025)
    r["rep2"] = one(dict(a=P(75), c=kid), no, 2025)
    r["default group"] = one(dict(a=P(55), c=P(25, False, esa_income_reported=4_000)), no, 2025)
    r["two kids"] = one(dict(a=P(55), c=kid, d=kid), no, 2025)
    r["parent UC lcw"] = one(dict(a=P(55, uc_limited_capability_for_work=True), c=kid), dict(would_claim_uc=True), 2025)
    r["NI"] = one(dict(a=P(55), c=kid), no, 2022, "NORTHERN_IRELAND")
    r["Scot"] = one(dict(a=P(55), c=kid), no, 2025, "SCOTLAND")
    r["Scot2020"] = one(dict(a=P(55), c=kid), no, 2020, "SCOTLAND")
    r["disable"] = one(dict(a=P(55), c=kid), dict(would_claim_uc=True), 2025, reform={"gov.contrib.policyengine.disable_simulated_benefits": True})
    r["amount50"] = one(dict(a=P(55), c=kid), no, 2025, reform={"gov.dwp.cold_weather_payment.amount": 50})
    r["capital 16000"] = one(dict(a=P(55), c=kid), dict(would_claim_uc=False, esa_income_assessable_capital=16_000), 2025)
    r["kid neg report"] = one(dict(a=P(55), c=P(25, False, esa_income_reported=-5)), no, 2025)
    r["kid 67"] = one(dict(a=P(90), c=P(67, False, esa_income_reported=4_000)), no, 2025)
    r["3267 p2"] = one(dict(a=P(45, esa_income_reported=4_000, esa_includes_support_component=True), b=P(42, esa_income_reported=1_200, esa_includes_support_component=False)), dict(would_claim_uc=True), 2025, "SCOTLAND", {"gov.contrib.policyengine.disable_simulated_benefits": True})
    r["mixed 70/60"] = one(dict(a=P(70, esa_income_reported=4_000, esa_includes_support_component=True), b=P(60, esa_income_reported=1_200, esa_includes_support_component=False)), no, 2025)
    raise AssertionError("LOOK " + " | ".join(f"{k} {v}" for k, v in r.items()))
