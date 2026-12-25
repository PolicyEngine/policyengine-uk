import copy
LINES = []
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


def look_review_household_2016():
    out = {}
    for key in (None, "2016-02-01", "2016-02", "2016-01-01", "2016-01"):
        reform = {W % 2: {key: 9.0}} if key else None
        sim = build([one(22, 12300), one(22, 12647.99), one(22, 12648)], 2016, reform)
        p = sim.tax_benefit_system.parameters.gov.hmrc.minimum_wage.non_apprentice.brackets[2].amount
        out[key] = (p("2016-01-01"), p("2016-02-01"), p("2016-10-06"), reading(sim, 2016)[0][2], groups(sim, 2016))
    LINES.append(("RESULT", out))
    for key in (None, "2016-02-01", "2016-02"):
        assert out[key][3] == 6.95
        assert out[key][4] == ["LIGHT_TOUCH", "LIGHT_TOUCH", "NO_REQUIREMENTS"]


def look_review_household_2080():
    sim = build([one(22, 160000)], 2080, {W % 2: {"2080-07-01.2080-12-31": 100.0}})
    e = float(sim.calculate("uc_gross_earned_income", 2080)[0])
    LINES.append(("RESULT", e, reading(sim, 2080), groups(sim, 2080)))
    assert reading(sim, 2080)[0][2] == 100 and groups(sim, 2080) == ["LIGHT_TOUCH"]


def look_expected_hours_for_one():
    s = build([[{"age": 30, "uc_expected_hours": 20}, {"age": 30}]], 2026)
    LINES.append(("RESULT", s.calculate("uc_expected_hours", 2026), groups(s, 2026)))


def look_later_changes_to_a_built_simulation():
    sim = build([one(22, 12300)], 2016, {W % 2: {"2016-01-01": 5.0}})
    sim.apply_parameter_changes({"gov.hmrc.income_tax.allowances.personal_allowance.amount": {"2016": 9000}})
    a = reading(sim, 2016)[0][2]
    sim2 = build([one(22, 12300)], 2016, {W % 2: {"2016-02-01": 5.0}})
    sim2.apply_parameter_changes({W % 2: {"2016-07-01.2016-12-31": 8.0}})
    b = reading(sim2, 2016)[0][2]
    c = reading(copy.deepcopy(sim2.tax_benefit_system.parameters) and sim2, 2016)[0][2]
    LINES.append(("RESULT", a, b, c))
    assert (a, b) == (5.0, 8.0)
    assert reading(build([one(22, 1)], 2016), 2016)[0][2] == 6.95


def look_neighbouring_parameters_january_keys():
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
    LINES.append(("RESULT", out))


def test_partner_cases_and_reports():
    for f in (look_review_household_2016, look_review_household_2080, look_expected_hours_for_one, look_later_changes_to_a_built_simulation, look_neighbouring_parameters_january_keys):
        f()
    year = 2016
    hours = "uc_expected_hours"
    sim = build([one(22, 12300)], 2026, {W % 4: {"2026": 0.0}})
    LINES.append(("zero wage", groups(sim, 2026)))
    s = build([[{"age": 30, hours: 35, "employment_income": 100}, {"age": 30}], [{"age": 40}]], 2026)
    LINES.append(("hours for one", [float(x) for x in s.calculate(hours, 2026)], groups(s, 2026)))
    from policyengine_uk.utils.scenario import Scenario
    b = build([one(22, 12300)], 2016)
    Scenario.from_reform({W % 2: {"2016-01": 9.0}}).apply(b)
    LINES.append(("built jan", reading(b, 2016)))
    for x in LINES:
        s = str(x)
        for i in range(0, len(s), 300):
            print("LOOK", s[i : i + 300])
    raise AssertionError("LOOK")
