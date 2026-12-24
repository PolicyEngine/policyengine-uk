import numpy as np, pytest, pandas as pd
from policyengine_core.reforms import Reform
from policyengine_uk import Simulation
from policyengine_uk.model_api import *
from policyengine_uk.utils.supplied_inputs import set_model_value

INCOME = "tax_credits_current_year_income"
CHILD = "meets_child_tax_credit_criteria_for_targeted_childcare_entitlement"
WORKING = "meets_working_tax_credit_criteria_for_targeted_childcare_entitlement"


def fam(year, claimants, region="LONDON", others=(), award="child_tax_credit", fam2=False):
    people = {}
    names = []
    for i, c in enumerate(claimants):
        n = f"a{i}"
        names.append(n)
        people[n] = {"age": {year: 40}, **{k: {year: v} for k, v in c.items()}}
    people["a0"]["is_benunit_head"] = {year: True}
    people["kid"] = {"age": {year: 2}}
    bus = {"b": {"members": names + ["kid"], "is_married": {year: len(names) == 2}, award: {year: 1}}}
    hh = {"h": {"members": names + ["kid"], "region": {year: region}}}
    for j, o in enumerate(others):
        n = f"o{j}"
        people[n] = {"age": {year: 30}, **{k: {year: v} for k, v in o.items()}}
        bus[f"ob{j}"] = {"members": [n]}
        if fam2:
            hh[f"oh{j}"] = {"members": [n], "region": {year: region}}
        else:
            hh["h"]["members"].append(n)
    return {"people": people, "benunits": bus, "households": hh}


LINES = []


def show(tag, x):
    LINES.append(f"CE {tag} {x}")


def tell():
    lines, LINES[:] = LINES[:], []
    raise AssertionError("\n".join(["", *lines]))


P = dict(employee_pension_contributions_reported=2000.08, personal_pension_contributions=33000.04)
Q = dict(employee_pension_contributions_reported=2000.01, personal_pension_contributions=33000.01)


@pytest.mark.parametrize("year,award,var", [(2017, "working_tax_credit", WORKING), (2024, "child_tax_credit", CHILD), (2017, "child_tax_credit", CHILD)])
@pytest.mark.parametrize("region", ["LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND"])
@pytest.mark.parametrize("other", [False, True])
def test_reviewer(year, award, var, region, other):
    others = [dict(employment_income=77.77, personal_pension_contributions=12345.67)] if other else []
    a = Simulation(situation=fam(year, [dict(employment_income=43095.12, **P)] * 2, region, others, award))
    b = Simulation(situation=fam(year, [dict(employment_income=43095.02, **Q), dict(employment_income=43095.03, **Q)], region, others, award))
    r = [float(a.calculate(INCOME, year)[0]), bool(a.calculate(var, year)[0]), float(b.calculate(INCOME, year)[0]), bool(b.calculate(var, year)[0])]
    show(f"reviewer {year} {award} {region} {other}", r)
    assert r == [16190.0, True, float(np.float32(16190.01)), False]


@pytest.mark.parametrize("total", [35000.13, 35000.11, 35000.12, 12000.0])
@pytest.mark.parametrize("where_", ["own", "clone", "branch", "child_of_set"])
def test_model_value(total, where_):
    s = Simulation(situation=fam(2024, [dict(employment_income=60000, **P)] * 2))
    arr = np.array([total, total, 0.0])
    if where_ == "branch":
        s = s.get_branch("x")
    set_model_value(s, "pension_contributions", 2024, arr)
    if where_ == "clone":
        s = s.clone()
    if where_ == "child_of_set":
        s = s.get_branch("y")
    got = round(120000 - float(s.calculate(INCOME, 2024)[0]), 2)
    show(f"model value {where_} {total}", got)
    assert got == round(2 * total, 2)


@pytest.mark.parametrize("seed", range(4))
def test_random_other_routes(seed):
    """Lodgers in other benefit units, reported State Pension, entered totals."""
    rng = np.random.default_rng(seed)
    year = int(rng.choice([2016, 2020, 2024]))
    bad = []
    for k in range(25):
        c = [int(rng.integers(0, 4000_00)) for _ in range(6)]
        lodger = [int(rng.integers(1000_00, 9000_00)) for _ in range(3)]
        target = 16190_00 + int(rng.integers(-1, 2))
        lod = max(sum(lodger) - 7500_00, 0)
        # head: lodgers rent, dividends; partner: misc income
        step1 = max(lod + c[0] + c[1] - 300_00, 0)
        rest = step1 + c[2] - c[3] - c[4]
        pay = target - rest
        pen = 0
        if pay < 0:
            pen = -pay + 37; pay = 37
        s = Simulation(situation=fam(year, [
            dict(employment_income=pay / 100, dividend_income=c[0] / 100, personal_pension_contributions=(c[3] + pen) / 100, is_household_head=True),
            dict(other_investment_income=c[1] / 100, statutory_sick_pay=c[2] / 100, employee_pension_contributions_reported=c[4] / 100)],
            others=[dict(rent_paid_as_lodger=x / 100) for x in lodger]))
        inc = float(s.calculate(INCOME, year)[0]); ok = bool(s.calculate(CHILD, year)[0])
        rr = float(s.calculate("rent_a_room_receipts", year)[0])
        if round(inc * 100) != target or ok != (target <= 16190_00) or abs(inc-target/100) > .003:
            bad.append((year, target, inc, ok, rr, sum(lodger) / 100))
    show(f"random {seed} {year}", bad)
    assert not bad


@pytest.mark.parametrize("year", [2016, 2022, 2024])
def test_reported_state_pension(year):
    LINES.clear()
    out = []
    rng = np.random.default_rng(5)
    for k in range(20):
        sp = [int(rng.integers(5000_00, 13000_00)) for _ in range(2)]
        t = 16190_00 + k % 3 - 1
        pens = int(rng.integers(0, 3000_00))
        pay = t + pens - (sum(sp) - 300_00)
        extra = 0
        if pay < 0:
            extra = -pay; pay = 0
        s = fam(year, [dict(state_pension_reported=x / 100) for x in sp])
        for n in ("a0", "a1"):
            s["people"][n]["age"] = {year: 72}
        s["people"]["a0"]["employment_income"] = {year: pay / 100}
        s["people"]["a1"]["personal_pension_contributions"] = {year: (pens + extra) / 100}
        s = Simulation(situation=s)
        inc = float(s.calculate(INCOME, year)[0])
        out.append((round(inc * 100) - t, round(float(s.calculate("state_pension", year).sum()) - sum(sp) / 100, 4), bool(s.calculate(CHILD, year)[0]) == (t <= 16190_00)))
    show(f"state pension {year}", out)
    tell()


def test_edges():
    LINES.clear()
    def inc(sit, year=2024, **kw):
        return round(float(Simulation(situation=sit, **kw).calculate(INCOME, year)[0]), 4)
    r = {}
    r["zero"] = inc(fam(2024, [{}]))
    r["neg property"] = inc(fam(2024, [dict(property_income=-500.25, employment_income=1000)]))
    r["prop costs over"] = inc(fam(2024, [dict(property_income=500.25, property_finance_costs=900, employment_income=1000)]))
    r["300 exactly"] = inc(fam(2024, [dict(other_investment_income=150.01), dict(other_investment_income=149.99)]))
    r["300.01"] = inc(fam(2024, [dict(other_investment_income=150.02), dict(other_investment_income=149.99)]))
    r["deduction floor"] = inc(fam(2024, [dict(employment_income=100, personal_pension_contributions=5000)]))
    r["gift aid"] = inc(fam(2024, [dict(employment_income=13000, gift_aid=80)]))
    r["child pension ignored"] = inc(fam(2024, [dict(employment_income=13000)], others=[dict(personal_pension_contributions=900)]))
    r["entered pc zero beside parts"] = inc(fam(2024, [dict(employment_income=50000, pension_contributions=0, **P)]))
    r["entered pc for partner only"] = inc(fam(2024, [dict(employment_income=50000, **P), dict(pension_contributions=100.01)]))
    r["entered pension by adult child"] = inc(fam(2024, [dict(employment_income=50000, **P)], others=[dict(pension_contributions=100.01)]))
    r["150k pay"] = inc(fam(2024, [dict(employment_income=150000.13, personal_pension_contributions=133810.13)]))
    r["entered state pension"] = inc(fam(2024, [dict(state_pension=9000.37)]))
    for y in (2025, 2026, 2030):
        s = Simulation(situation=fam(2024, [dict(employment_income=43095.12, property_income=3000.33, gift_aid=100.03, **P)]))
        g = lambda v: float(s.calculate(v, y)[0])
        hand = max(g("property_income_after_finance_costs") - 300, 0) + g("employment_income") - g("pension_contributions") - g("gift_aid_grossed_up")
        r[f"carried {y}"] = (round(g(INCOME), 4), round(hand, 4))
    # reforms
    base = fam(2024, [dict(employment_income=30000, gift_aid=80, basic_state_pension=1000.11, additional_state_pension=2000.22)])
    r["base"] = inc(base)
    r["basic rate 25%"] = inc(base, reform={"gov.hmrc.income_tax.rates.uk[0].rate": 0.25})
    r["SP +10%"] = inc(base, reform={"gov.contrib.cec.state_pension_increase": 0.1})
    r["SP abolished"] = inc(base, reform={"gov.contrib.abolish_state_pension": True})
    r["bi"] = inc(base, reform={"gov.contrib.ubi_center.basic_income.amount.by_age.working_age": 10, "gov.contrib.ubi_center.basic_income.interactions.include_in_means_tests": True})
    for k, v in r.items():
        show(k, v)
    tell()


def test_hand_table():
    LINES.clear()
    for pay, extra, want in [(10000, dict(other_investment_income=1000), 1309.55), (10000, dict(personal_pension_contributions=1000), 2006.55), (13000, dict(gift_aid=80), 407.55), (10000, dict(statutory_sick_pay=1000), 1186.55), (10000, dict(statutory_sick_pay=1000, personal_pension_contributions=1000), 1596.55), (10000, {}, 1596.55), (13000, {}, 366.55)]:
        s = {"people": {"p": {"age": {2024: 60}, "weekly_hours": {2024: 16}, "employment_income": {2024: pay}, **{k: {2024: v} for k, v in extra.items()}}},
             "benunits": {"b": {"members": ["p"], "would_claim_WTC": {2024: True}, "working_tax_credit_reported": {2024: 1}}}, "households": {"h": {"members": ["p"]}}}
        try:
            show(f"table {pay} {extra} want {want}", float(Simulation(situation=s).calculate("working_tax_credit", 2024)[0]))
        except Exception as e:
            show("table error", repr(e)[:300])
    tell()


