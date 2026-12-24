"""Properties of the Pension Credit reported-capital override.

`pension_credit_reported_capital` (benefit unit, default -1) replaces the
household proxy in `pension_credit_assessable_capital` when it is 0 or more.
Pension Credit counts the claimant's capital and, under the State Pension
Credit Act 2002 s. 5, the partner's, which a survey's benefit-unit capital
measure records directly.

Invariants, over generated households of one or two benefit units:

1. Override identity: a pension-age unit with reported capital R >= 0 has
   assessable capital R, whatever the household holds.
2. Default differential: with nothing reported, assessable capital equals the
   household proxy recomputed here from the inputs (household sources, valued
   under SPC Regs 2002 reg. 19 with savings at face value and the others at
   90%, times the unit's share of the household's pension-age adults, rounded
   down to the penny, plus whole-pound person sources of the claimant or partner).
3. Locality: reporting capital for one unit never changes another unit's
   assessable capital. The strategy for this property always gives the other
   unit someone over State Pension age, nothing recorded and household capital,
   so a leak would show.
4. Bounds: assessable capital is never negative, and is 0 for a unit with no
   one over State Pension age.
5. Monotonicity: the guarantee credit never rises with reported capital, and
   nor does total entitlement when all income is savings credit qualifying
   income (the generated households have no excluded income).
   Intended exception (SPCA 2002 s. 3): with income that the savings credit
   excludes (reg. 9), such as contributory ESA, deemed income from capital
   phases the savings credit in at 60% but tapers it at only 40% above the
   minimum guarantee, so entitlement can rise with capital. A pinned case
   checks that it does.
6. Deemed income: for reported capital R it is ceil(max(0, R - 10,000) / 500)
   pounds a week (SPC Regs 2002 reg 15(6)).
7. Rounding differential: comparing awards only where a penny moves deemed
   income gives the same capital and entitlement as comparing every award.
"""

import math
from pathlib import Path

import numpy as np
import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st
from policyengine_core.model_api import YEAR as YEAR_PERIOD
from policyengine_core.periods import period as period_
from policyengine_core.reforms import Reform
from policyengine_core.variables import Variable

from policyengine_uk import Simulation
from policyengine_uk.entities import BenUnit, Household
from policyengine_uk.model_api import WEEKS_IN_YEAR

YEAR = 2025
SETTINGS = settings(
    max_examples=20,
    deadline=None,
    derandomize=True,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.data_too_large],
)
money = st.integers(min_value=0, max_value=200_000)
ages = st.sampled_from([30, 50, 67, 72, 80, 90])
reported = st.one_of(st.just(-1), st.integers(min_value=0, max_value=60_000))


@st.composite
def households(draw):
    two_units = draw(st.booleans())
    units = []
    people = {}
    for u in range(2 if two_units else 1):
        size = draw(st.integers(min_value=1, max_value=2))
        names = [f"p{u}_{i}" for i in range(size)]
        for name in names:
            people[name] = {
                "age": draw(ages),
                "state_pension": draw(st.integers(min_value=0, max_value=12_000)),
                "lifetime_isa_countable_capital": draw(st.sampled_from([0, 0, 5_000])),
            }
        units.append({"members": names, "reported": draw(reported)})
    household = {
        "savings": draw(money),
        "owned_land": draw(st.sampled_from([0, 0, 25_000])),
        "corporate_wealth": draw(st.sampled_from([0, 40_000])),
    }
    return people, units, household


def simulate(people, units, household, overrides=None, reform=None):
    year = str(YEAR)
    benunits = {}
    for i, unit in enumerate(units):
        value = unit["reported"] if overrides is None else overrides[i]
        benunits[f"b{i}"] = {
            "members": unit["members"],
            "pension_credit_reported_capital": {year: value},
        }
    # Every unit is a single adult or a couple whatever the age gap, so the
    # roles are supplied rather than left to the age presumption (which reads
    # a member 20+ years younger as the claimant's child).
    situation = {
        "people": {
            name: {
                **{k: {year: v} for k, v in person.items()},
                "is_claimant_or_partner": {year: True},
            }
            for name, person in people.items()
        },
        "benunits": benunits,
        "households": {
            "h": {
                "members": list(people),
                **{k: {year: v} for k, v in household.items()},
            }
        },
    }
    return Simulation(situation=situation, reform=reform)


def proxy(people, units, household, index):
    """Compute the capital proxy in integer pence for whole-pound inputs."""
    sale_expense_sources = [
        "owned_land",
        "other_residential_property_value",
        "non_residential_property_value",
        "corporate_wealth",
    ]
    # SPC Regs 2002 reg. 19(a): sources whose sale would incur expenses (land,
    # property, shares) are valued at 90%; savings at face value.
    household_pence = 100 * household.get("savings", 0) + 90 * sum(
        household.get(source, 0) for source in sale_expense_sources
    )
    sp_age = {name: p["age"] >= 66 for name, p in people.items()}
    unit = units[index]["members"]
    unit_sp = sum(sp_age[n] for n in unit)
    household_sp = sum(sp_age.values())
    if unit_sp == 0:
        return 0.0
    person = sum(
        people[n]["lifetime_isa_countable_capital"]
        for n in unit
        if people[n]["age"] >= 18
    )
    return (household_pence * unit_sp // household_sp + 100 * person) / 100


@SETTINGS
@given(households())
def test_override_default_bounds_and_deemed_income(case):
    people, units, household = case
    sim = simulate(people, units, household)
    capital = sim.calculate("pension_credit_assessable_capital", YEAR)
    deemed = sim.calculate("pension_credit_deemed_income", YEAR)
    for i, unit in enumerate(units):
        any_sp = any(people[n]["age"] >= 66 for n in unit["members"])
        assert capital[i] >= 0
        if not any_sp:
            assert capital[i] == 0
        elif unit["reported"] >= 0:
            assert capital[i] == unit["reported"]
            steps = math.ceil(max(0, unit["reported"] - 10_000) / 500)
            assert deemed[i] == np.float32(steps * WEEKS_IN_YEAR)
        else:
            assert capital[i] == np.float32(proxy(people, units, household, i))


@st.composite
def two_unit_households(draw):
    """Two units; the second has someone over State Pension age, records no
    capital and shares non-zero household capital, so a leak would show."""
    people = {
        "a0": {"age": draw(ages), "state_pension": draw(money)},
        "b0": {"age": draw(st.sampled_from([67, 72, 80, 90])), "state_pension": 0},
    }
    if draw(st.booleans()):
        people["b1"] = {"age": draw(ages), "state_pension": 0}
    for person in people.values():
        person["lifetime_isa_countable_capital"] = draw(st.sampled_from([0, 5_000]))
    units = [
        {"members": ["a0"], "reported": -1},
        {"members": [n for n in people if n.startswith("b")], "reported": -1},
    ]
    household = {
        "savings": draw(st.integers(min_value=1_000, max_value=200_000)),
        "owned_land": draw(st.sampled_from([0, 25_000])),
        "corporate_wealth": draw(st.sampled_from([0, 40_000])),
    }
    return people, units, household


@SETTINGS
@given(two_unit_households(), st.integers(min_value=0, max_value=60_000))
def test_locality(case, value):
    people, units, household = case
    before = simulate(people, units, household, overrides=[-1, -1])
    after = simulate(people, units, household, overrides=[value, -1])
    assert before.calculate("pension_credit_assessable_capital", YEAR)[1] > 0
    assert np.isclose(
        before.calculate("pension_credit_assessable_capital", YEAR)[1],
        after.calculate("pension_credit_assessable_capital", YEAR)[1],
    )


@SETTINGS
@given(
    households(),
    st.integers(min_value=0, max_value=60_000),
    st.integers(min_value=0, max_value=60_000),
)
def test_entitlement_never_rises_with_reported_capital(case, a, b):
    # The generated households have no income the savings credit excludes,
    # so total entitlement is monotone here; see the intended exception below.
    people, units, household = case
    low, high = sorted([a, b])
    overrides_low = [low] + [u["reported"] for u in units[1:]]
    overrides_high = [high] + [u["reported"] for u in units[1:]]
    low_sim = simulate(people, units, household, overrides_low)
    high_sim = simulate(people, units, household, overrides_high)
    for variable in ["guarantee_credit", "pension_credit_entitlement"]:
        assert (
            high_sim.calculate(variable, YEAR)[0]
            <= low_sim.calculate(variable, YEAR)[0] + 1e-6
        )


def test_intended_exception_savings_credit_rises_with_capital():
    """SPCA 2002 s. 3: with income the savings credit excludes (contributory
    ESA, reg. 9), 500 pounds more capital adds 1 pound a week of deemed income
    to both incomes: amount A rises by 60p and amount B by 40p, so the savings
    credit rises by 20p a week (10.40 a year)."""

    def entitlement(capital):
        sim = Simulation(
            situation={
                "people": {
                    "p": {
                        "age": {str(YEAR): 80},
                        "state_pension": {str(YEAR): 10_900},
                        "esa_contrib": {str(YEAR): 1_300},
                    }
                },
                "benunits": {
                    "b": {
                        "members": ["p"],
                        "pension_credit_reported_capital": {str(YEAR): capital},
                    }
                },
                "households": {"h": {"members": ["p"]}},
            }
        )
        return sim.calculate("pension_credit_entitlement", YEAR)[0]

    assert np.isclose(entitlement(10_500) - entitlement(10_000), 0.2 * WEEKS_IN_YEAR)


def test_capital_proxy_oracle_rounds_each_units_share_down():
    people = {
        name: {"age": 72, "state_pension": 0, "lifetime_isa_countable_capital": 0}
        for name in ("a", "b", "c")
    }
    units = [
        {"members": ["a"], "reported": -1},
        {"members": ["b", "c"], "reported": -1},
    ]
    household = {"savings": 1}
    expected = [0.33, 0.66]
    sim = simulate(people, units, household)
    np.testing.assert_array_equal(
        sim.calculate("pension_credit_assessable_capital", YEAR),
        np.asarray(expected, dtype=np.float32),
    )
    assert [proxy(people, units, household, i) for i in range(2)] == expected


def rounding_names(sim):
    """The names the capital formula reads. Core gives every system its own
    copy of each variable file."""
    variables = sim.tax_benefit_system.variables
    formula = variables["pension_credit_assessable_capital"].get_formula(period_(YEAR))
    return formula.__globals__


@pytest.mark.parametrize(
    "reform",
    [
        None,
        {"gov.dwp.pension_credit.income.capital.lower_threshold": 5_000},
        {"gov.contrib.conservatives.cb_hitc_household": True},
    ],
    ids=["current-law", "parameter-reform", "model-reform"],
)
def test_rounding_compares_no_awards_where_deemed_income_cannot_move(
    monkeypatch, reform
):
    """Comparing two awards calculates Pension Credit twice more, which in
    survey data some fraction of a penny would otherwise always cause."""

    def refuse(*args):
        raise AssertionError("The formula compared two awards.")

    sim = simulate(
        {"p": {"age": 80, "state_pension": 10_900, "esa_contrib": 1_300}},
        [{"members": ["p"], "reported": -1}],
        {"owned_land": 111.12},
        reform=reform,
    )
    monkeypatch.setitem(rounding_names(sim), "entitlement_at_capital", refuse)
    assert sim.calculate("pension_credit_assessable_capital", YEAR)[0] == 100


@given(
    step=st.integers(min_value=0, max_value=12),
    pennies=st.integers(min_value=-3, max_value=3),
    state_pension=st.integers(min_value=0, max_value=13_000),
    esa=st.sampled_from([0, 1_300]),
)
@SETTINGS
def test_comparing_awards_only_where_deemed_income_moves_changes_nothing(
    step, pennies, state_pension, esa
):
    # Land within threepence of the value that, less 10%, is on a step.
    land = round((10_000 + 500 * step) / 0.9, 2) + pennies / 100
    sims = [
        simulate(
            {"p": {"age": 80, "state_pension": state_pension, "esa_contrib": esa}},
            [{"members": ["p"], "reported": -1}],
            {"owned_land": land},
        )
        for _ in range(2)
    ]
    rounding_names(sims[1])["uses_outside_definition"] = lambda benunit: True
    for name in ("pension_credit_assessable_capital", "pension_credit_entitlement"):
        shortcut, every_award = (sim.calculate(name, YEAR) for sim in sims)
        np.testing.assert_array_equal(shortcut, every_award, err_msg=name)


def test_pension_credit_reads_its_capital_only_through_deemed_income():
    """The rounding relies on this. Housing Benefit and Council Tax Reduction
    read the capital too, but Pension Credit reads neither of them. If a new
    file belongs here, check that Pension Credit doesn't depend on it, or
    allow for it in pension_credit_assessable_capital."""
    package = Path(__file__).parents[1]
    readers = {
        path.stem
        for folder in ("variables", "utils", "reforms", "scenarios", "data")
        for path in (package / folder).rglob("*.py")
        if '"pension_credit_assessable_capital"' in path.read_text()
    }
    assert readers == {
        "pension_credit_assessable_capital",
        "pension_credit_deemed_income",
        "housing_benefit_assessable_capital",
        "council_tax_reduction_assessable_capital",
    }


def test_rounding_compares_entitlement_under_the_active_tariff():
    class pension_credit_deemed_income(Variable):
        value_type = float
        entity = BenUnit
        definition_period = YEAR_PERIOD

        def formula(benunit, period, parameters):
            return 52 * (benunit("pension_credit_assessable_capital", period) > 100)

    class LowerTariffThreshold(Reform):
        def apply(self):
            self.update_variable(pension_credit_deemed_income)

    sim = simulate(
        {"p": {"age": 80, "state_pension": 10_900, "esa_contrib": 1_300}},
        [{"members": ["p"], "reported": -1}],
        {"owned_land": 111.12},
        reform=LowerTariffThreshold,
    )
    np.testing.assert_array_equal(
        sim.calculate("pension_credit_assessable_capital", YEAR),
        np.array([100.01], dtype=np.float32),
    )
    np.testing.assert_array_equal(
        sim.calculate("pension_credit_deemed_income", YEAR), [52]
    )
    np.testing.assert_allclose(
        sim.calculate("pension_credit_entitlement", YEAR),
        [208.056],
        atol=0.002,
        rtol=0,
    )


def test_rounding_compares_awards_when_income_reads_capital():
    class pension_credit_income(Variable):
        value_type = float
        entity = BenUnit
        definition_period = YEAR_PERIOD

        def formula(benunit, period, parameters):
            capital = benunit("pension_credit_assessable_capital", period)
            return 12_200 + 52 * (capital > 100)

    class CapitalDependentIncome(Reform):
        def apply(self):
            self.update_variable(pension_credit_income)

    sim = simulate(
        {"p": {"age": 80, "state_pension": 10_900, "esa_contrib": 1_300}},
        [{"members": ["p"], "reported": -1}],
        {"owned_land": 111.12},
        reform=CapitalDependentIncome,
    )
    # Both candidates have zero standard tariff. Only the higher one
    # raises income and, through Savings Credit, the combined award.
    assert sim.calculate("pension_credit_deemed_income", YEAR)[0] == 0
    np.testing.assert_allclose(
        sim.calculate("pension_credit_entitlement", YEAR), [208.056], atol=0.002, rtol=0
    )
    assert sim.calculate("pension_credit_assessable_capital", YEAR)[0] == np.float32(
        100.01
    )
    assert sim.calculate("pension_credit_income", YEAR)[0] == 12_252


def test_rounding_compares_an_award_formula_that_reads_capital_directly():
    class pension_credit_entitlement(Variable):
        value_type = float
        entity = BenUnit
        definition_period = YEAR_PERIOD

        def formula(benunit, period, parameters):
            return 208 * (benunit("pension_credit_assessable_capital", period) > 100)

    class DirectCapitalAward(Reform):
        def apply(self):
            self.update_variable(pension_credit_entitlement)

    sim = simulate(
        {"p": {"age": 80, "state_pension": 0}},
        [{"members": ["p"], "reported": -1}],
        {"owned_land": 111.12},
        reform=DirectCapitalAward,
    )
    np.testing.assert_array_equal(
        sim.calculate("pension_credit_assessable_capital", YEAR),
        np.array([100.01], dtype=np.float32),
    )
    np.testing.assert_array_equal(
        sim.calculate("pension_credit_deemed_income", YEAR), [0]
    )
    np.testing.assert_array_equal(
        sim.calculate("pension_credit_entitlement", YEAR), [208]
    )


def test_missing_capital_does_not_block_other_units_rounding():
    class share_like_capital_with_sale_expenses(Variable):
        value_type = float
        entity = Household
        definition_period = YEAR_PERIOD

        def formula(household, period, parameters):
            return np.where(household("owned_land", period) > 0, 0, np.nan)

    class MissingShareCapital(Reform):
        def apply(self):
            self.update_variable(share_like_capital_with_sale_expenses)

    year = str(YEAR)
    sim = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {year: 80},
                    "state_pension": {year: 10_900},
                    "esa_contrib": {year: 1_300},
                },
                "b": {"age": {year: 80}},
            },
            "benunits": {"a": {"members": ["a"]}, "b": {"members": ["b"]}},
            "households": {
                "a": {"members": ["a"], "owned_land": {year: 11_111.12}},
                "b": {"members": ["b"]},
            },
        },
        reform=MissingShareCapital,
    )
    np.testing.assert_array_equal(
        sim.calculate("pension_credit_assessable_capital", YEAR),
        np.array([10_000.01, np.nan], dtype=np.float32),
    )
    np.testing.assert_allclose(
        sim.calculate("pension_credit_entitlement", YEAR)[0],
        208.056,
        atol=0.002,
        rtol=0,
    )
