import copy
import random
import numpy as np
import pytest
from policyengine_core.periods import instant, period
from policyengine_uk import Simulation
from policyengine_uk.system import system
from policyengine_uk.utils.uc_earnings_threshold import minimum_wage_in_october

pytestmark = pytest.mark.filterwarnings("ignore")
W = "gov.hmrc.minimum_wage.non_apprentice[%d].amount"
A = "gov.hmrc.minimum_wage.apprentice"
B = "gov.dwp.universal_credit.work_requirements.administrative_earnings_threshold."
AET = "uc_meets_administrative_earnings_threshold"


def build(families, year, reform=None, region=None, **kw):
    P, U, H = {}, {}, {}
    for i, fam in enumerate(families):
        names = []
        for j, person in enumerate(fam):
            n = f"p{i}_{j}"
            P[n] = {k: {year: v} for k, v in person.items()}
            names.append(n)
        U[f"b{i}"] = {"members": names}
        H[f"h{i}"] = {"members": names, "region": {year: region or "LONDON"},
                      "rent": {year: 12000}, "tenure_type": {year: "RENT_PRIVATELY"},
                      "brma": {year: "INNER_NORTH_LONDON"} if not region else {year: "INNER_NORTH_LONDON"}}
        U[f"b{i}"]["is_uc_entitled"] = {year: True}
    return Simulation(situation={"people": P, "benunits": U, "households": H}, reform=reform, **kw)


def groups(sim, year):
    v = sim.calculate("uc_work_related_group", year)
    return [str(x) for x in np.asarray(v)]


def reading(sim, year):
    scale, app = minimum_wage_in_october(period(year), sim.tax_benefit_system.parameters)
    return [float(x) for x in scale.amounts], float(app)


def one(age, pay, **more):
    return [{"age": age, "employment_income": pay, "uc_expected_hours": 35, **more}]


def test_review_household_2016():
    out = {}
    for key in (None, "2016-02-01", "2016-02", "2016-01-01", "2016-01"):
        reform = {W % 2: {key: 9.0}} if key else None
        sim = build([one(22, 12300), one(22, 12647.99), one(22, 12648)], 2016, reform)
        p = sim.tax_benefit_system.parameters.gov.hmrc.minimum_wage.non_apprentice.brackets[2].amount
        out[key] = (p("2016-01-01"), p("2016-02-01"), p("2016-10-06"), reading(sim, 2016)[0][2], groups(sim, 2016))
    print("RESULT", out)
    for key in (None, "2016-02-01", "2016-02"):
        assert out[key][3] == 6.95
        assert out[key][4] == ["LIGHT_TOUCH", "LIGHT_TOUCH", "NO_REQUIREMENTS"]


def test_review_household_2080():
    sim = build([one(22, 160000)], 2080, {W % 2: {"2080-07-01.2080-12-31": 100.0}})
    e = float(sim.calculate("uc_gross_earned_income", 2080)[0])
    print("RESULT", e, reading(sim, 2080), groups(sim, 2080))
    assert reading(sim, 2080)[0][2] == 100 and groups(sim, 2080) == ["LIGHT_TOUCH"]


def test_expected_hours_for_one():
    s = build([[{"age": 30, "uc_expected_hours": 20}, {"age": 30}]], 2026)
    print("RESULT", s.calculate("uc_expected_hours", 2026), groups(s, 2026))


@pytest.mark.parametrize("seed", range(24))
def test_drawn_reform_dictionaries(seed):
    """Dated keys on the law's timeline, single days and months on the year's."""
    draw = random.Random(seed)
    band = draw.choice([0, 1, 2, 3, 4, "a"])
    path = A if band == "a" else W % band
    base = system.parameters.gov.hmrc.minimum_wage
    base = base.apprentice if band == "a" else base.non_apprentice.brackets[band].amount
    dated, single, changes = [], [], {}
    for n in range(draw.randrange(1, 5)):
        y, value = draw.choice([2016, 2017, 2026, 2060, 2085]), 20.0 + n
        kind = draw.choice(["year", "range", "day", "month", "month"])
        m = draw.choice([1, 1, 2, 4, 5, 9, 10, 10, 12])
        if kind == "year":
            key, span, to = str(y), (f"{y}-04-06", f"{y+1}-04-05"), dated
        elif kind == "range":
            m2 = draw.randrange(m, 13)
            key = f"{y}-{m:02d}-03.{y}-{m2:02d}-27"
            span, to = (f"{y}-{m:02d}-03", f"{y}-{m2:02d}-27"), dated
        elif kind == "day":
            d = draw.choice(["01", "06", "07"])
            key = f"{y}-{m:02d}-{d}"
            span, to = (key, key), single
        else:
            key, span, to = f"{y}-{m:02d}", (f"{y}-{m:02d}-01", f"{y}-{m:02d}-31"), single
        if key in changes:
            continue
        changes[key] = value
        to.append((span, value))
    sim = build([one(30, 100)], 2026, {path: changes})
    p = sim.tax_benefit_system.parameters
    leaf = p.gov.hmrc.minimum_wage
    leaf = leaf.apprentice if band == "a" else leaf.non_apprentice.brackets[band].amount

    def lay(value, day, spans):
        for (a, b), v in spans:
            if a <= day <= b:
                value = v
        return value

    for y in (2015, 2016, 2017, 2018, 2026, 2027, 2059, 2060, 2061, 2084, 2085, 2086):
        april = lay(base(f"{y}-01-01"), f"{y}-04-30", dated)
        october = lay(base(f"{y}-10-06"), f"{y}-10-06", dated)
        year_now = lay(april, f"{y}-01-01", single)
        oct_now = lay(october, f"{y}-10-06", single)
        expected = year_now if year_now != april and oct_now == october else oct_now
        assert leaf(f"{y}-01-01") == year_now, (changes, y)
        amounts, app = reading(sim, y)
        got = app if band == "a" else amounts[band]
        assert got == expected, (changes, y, got, expected)
        # nobody else's rate moves
        base_amounts, base_app = minimum_wage_in_october(period(y), system.parameters)
        base_amounts = list(base_amounts.amounts)
        for i, x in enumerate(amounts):
            assert i == band or x == base_amounts[i]
        assert band == "a" or app == base_app


@pytest.mark.parametrize("region", ["LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND"])
def test_everyone_in_one_simulation(region):
    pays = {17: 4 * 35, 19: 5.55 * 35, 22: 6.95 * 35, 24: 6.95 * 35, 30: 7.2 * 35}
    fams = []
    for age, weekly in pays.items():
        t = int(weekly * 52 / 12 + 1e-9) * 12
        fams += [one(age, t), one(age, round(t - 0.01, 2)), one(age, 0), one(age, -500)]
    app = int(3.4 * 30 * 52 / 12) * 12
    fams += [one(19, app, is_apprentice=True), one(19, app - 0.01, is_apprentice=True)]
    fams += [[*one(22, 6000), *one(30, 6648)]]
    base = groups(build(fams, 2016, None, region), 2016)
    every = {W % b: {"2016-02": 9.0} for b in range(5)}
    every[A] = {"2016-02-01": 9.0}
    feb = groups(build(fams, 2016, every, region), 2016)
    print("RESULT", region, base)
    assert base == feb
    for i in range(5):
        assert base[4 * i] == "NO_REQUIREMENTS"
        assert base[4 * i + 1] in ("LIGHT_TOUCH", "ALL_REQUIREMENTS")
        assert base[4 * i + 2] == base[4 * i + 3] == "ALL_REQUIREMENTS"


def test_later_changes_to_a_built_simulation():
    sim = build([one(22, 12300)], 2016, {W % 2: {"2016-01-01": 5.0}})
    sim.apply_parameter_changes({"gov.hmrc.income_tax.allowances.personal_allowance.amount": {"2016": 9000}})
    a = reading(sim, 2016)[0][2]
    sim2 = build([one(22, 12300)], 2016, {W % 2: {"2016-02-01": 5.0}})
    sim2.apply_parameter_changes({W % 2: {"2016-07-01.2016-12-31": 8.0}})
    b = reading(sim2, 2016)[0][2]
    c = reading(copy.deepcopy(sim2.tax_benefit_system.parameters) and sim2, 2016)[0][2]
    print("RESULT", a, b, c)
    assert (a, b) == (5.0, 8.0)
    assert reading(build([one(22, 1)], 2016), 2016)[0][2] == 6.95


def test_neighbouring_parameters_january_keys():
    out = {}
    jsa = B + "jobseekers_allowance_addition."
    fams = [one(30, 5000), [*one(30, 3500), *one(30, 3500)]]
    for key in ("2020-01-01", "2020-01", "2020", "2020-02", "2020-10"):
        s = build(fams, 2020, {jsa + "single": {key: 40.0}, jsa + "couple": {key: 40.0}})
        out["jsa " + key] = [bool(x) for x in s.calculate(AET, 2020)]
    out["jsa base"] = [bool(x) for x in build(fams, 2020).calculate(AET, 2020)]
    for key in ("2026-01-01", "2026-01", "2026", "2026-10"):
        s = build([one(30, 12000)], 2026, {B + "hours.single": {key: 30}})
        out["hours " + key] = [bool(x) for x in s.calculate(AET, 2026)]
    allow = "gov.dwp.JSA.income.amount_over_25"
    s = build([one(30, 5000)], 2020, {allow: {"2020-01-01": 200.0}})
    out["allowance 2020-01-01"] = [bool(x) for x in s.calculate(AET, 2020)]
    print("RESULT", out)
