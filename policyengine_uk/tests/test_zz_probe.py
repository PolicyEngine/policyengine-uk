import copy
import numpy as np
import pytest
from policyengine_core.periods import period, instant
from policyengine_core.reforms import Reform
from policyengine_uk import Simulation
from policyengine_uk.system import system
from policyengine_uk.utils.scenario import Scenario
from policyengine_uk.utils.uc_earnings_threshold import minimum_wage_in_october

pytestmark = pytest.mark.filterwarnings("ignore")
W = "gov.hmrc.minimum_wage.non_apprentice[2].amount"
A = "gov.hmrc.minimum_wage.apprentice"


def old_reading(period, parameters):
    """The minimum wage rates in force on 6 October, halfway through the year.

    The rates rose on 1 October until 2016, and the model's yearly rate is the
    one in force on 30 April. A reform keyed to 1 January or to January alone
    sets the yearly rate without changing October's, so each rate that such a
    reform changes is the yearly one.
    """
    year = period.start.year
    january, february, october = [
        parameters(f"{year}-{day}").gov.hmrc.minimum_wage
        for day in ("01-01", "02-01", "10-06")
    ]

    def rate(yearly, next_month, in_october):
        return yearly if yearly != next_month else in_october

    scales = [p.non_apprentice for p in (january, february, october)]
    by_age = copy.copy(scales[-1])
    if len({len(scale.amounts) for scale in scales}) == 1:
        by_age.thresholds = list(map(rate, *(s.thresholds for s in scales)))
        by_age.amounts = list(map(rate, *(s.amounts for s in scales)))
    return by_age, rate(january.apprentice, february.apprentice, october.apprentice)



def situation(pay, year, rent=20000):
    return {
        "people": {"p": {"age": {year: 22}, "employment_income": {year: pay}, "uc_expected_hours": {year: 35}}},
        "benunits": {"b": {"members": ["p"], "is_uc_entitled": {year: True}}},
        "households": {"h": {"members": ["p"]}},
    }


def group(sim, year):
    return str(np.asarray(sim.calculate("uc_work_related_group", year))[0])


def both(params, year):
    out = []
    for f in (old_reading, minimum_wage_in_october):
        scale, app = f(period(year), params)
        out.append((list(scale.thresholds), list(scale.amounts), app))
    return out


def test_baseline_reading_is_the_same_as_before():
    for year in range(2015, 2095):
        old, new = both(system.parameters, year)
        assert old == new, year
        assert type(minimum_wage_in_october(period(year), system.parameters)[0]) is type(old_reading(period(year), system.parameters)[0])


@pytest.mark.parametrize("change,expected", [
    (None, "LIGHT_TOUCH"),
    ({W: {"2016-02-01": 9.0}}, "LIGHT_TOUCH"),
    ({W: {"2016-02": 9.0}}, "LIGHT_TOUCH"),
    ({W: {"2016-01-01": 5.0}}, "NO_REQUIREMENTS"),
])
def test_review_case_one(change, expected):
    assert group(Simulation(situation=situation(12300, 2016), reform=change), 2016) == expected


def test_review_case_two():
    change = {W: {"2080-07-01.2080-12-31": 100.0}}
    sim = Simulation(situation=situation(160000, 2080), reform=change)
    assert sim.calculate("uc_gross_earned_income", 2080)[0] == pytest.approx(159744, abs=1)
    assert group(sim, 2080) == "LIGHT_TOUCH"
    assert group(Simulation(situation=situation(160000, 2080)), 2080) == "NO_REQUIREMENTS"
    # the neighbouring years are as in current law
    p = sim.tax_benefit_system.parameters
    for year in (2079, 2081, 2090):
        assert both(p, year)[1] == both(system.parameters, year)[1]
    assert p.gov.hmrc.minimum_wage.non_apprentice.brackets[2].amount("2080-01-01") == system.parameters.gov.hmrc.minimum_wage.non_apprentice.brackets[2].amount("2080-01-01")


def rate(sim, year, age=22):
    scale, app = minimum_wage_in_october(period(year), sim.tax_benefit_system.parameters)
    return float(scale.calc(np.array([age]))[0]), app


KEYS = [
    ("2016-01-01", 9.0), ("2016-01", 9.0), ("2016-02-01", 6.95), ("2016-02", 6.95),
    ("2016-03", 6.95), ("2016-09", 6.95), ("2016-10", 9.0), ("2016-10-06", 9.0),
    ("2016-10-01", 6.95), ("2016-10-07", 6.95), ("2016-12", 6.95), ("2016", 9.0), ("2015-12", 6.95),
    ("2015-02", 6.95), ("2017-01", 6.95), ("2016-10-01.2016-12-31", 9.0),
    ("2016-01-01.2016-03-31", "x"),
]


@pytest.mark.parametrize("key,expected", KEYS)
def test_routes(key, expected):
    s = situation(12300, 2016)
    got = {}
    got["dict"] = rate(Simulation(situation=s, reform={W: {key: 9.0}}), 2016)[0]
    got["changes"] = rate(Simulation(situation=s, scenario=Scenario(parameter_changes={W: {key: 9.0}})), 2016)[0]
    built = Simulation(situation=s)
    try:
        Scenario.from_reform({W: {key: 9.0}}).apply(built)
        got["built"] = rate(built, 2016)[0]
    except ValueError as error:
        assert "contains no 1 January" in str(error)
    if "." not in key:
        class R(Reform):
            def apply(self):
                def modify(parameters):
                    parameters.gov.hmrc.minimum_wage.non_apprentice.brackets[2].amount.update(period=period(key), value=9.0)
                    return parameters
                self.modify_parameters(modify)
        got["class"] = rate(Simulation(situation=s, reform=R), 2016)[0]
    print(key, got)
    if expected != "x":
        # parameter_changes reads a January key as dates in the law, so the
        # yearly rate, that of 30 April, does not change
        assert got.pop("changes") == (6.95 if key.startswith("2016-01") else expected), got
        assert set(got.values()) == {expected}, got


def test_threshold_change_and_trace_and_clone():
    s = situation(12300, 2016)
    sim = Simulation(situation=s, reform={"gov.hmrc.minimum_wage.non_apprentice[4].threshold": {"2016-01-01": 24}})
    assert rate(sim, 2016, 24)[0] == 7.2
    sim = Simulation(situation=s, reform={"gov.hmrc.minimum_wage.non_apprentice[4].threshold": {"2016-02-01": 24}})
    assert rate(sim, 2016, 24)[0] == 6.95
    sim = Simulation(situation=s, trace=True)
    assert group(sim, 2016) == "LIGHT_TOUCH"
    sim = Simulation(situation=s, reform={W: {"2016-01-01": 5.0}})
    assert group(sim, 2016) == "NO_REQUIREMENTS"
    assert rate(sim.clone(), 2016)[0] == 5.0
    assert rate(sim.get_branch("other"), 2016)[0] == 5.0


@pytest.mark.parametrize("path,value", [(W, 6.7), (W, 6.95), (A, 3.3)])
def test_repeated_values(path, value):
    sim = Simulation(situation=situation(12300, 2016), reform={path: {"2016-01-01": value}})
    print(path, value, rate(sim, 2016))
