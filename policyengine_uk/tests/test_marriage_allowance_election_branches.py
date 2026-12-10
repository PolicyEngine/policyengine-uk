"""Engineering checks for the branches behind the Marriage Allowance election.

makes_marriage_allowance_election weighs each couple's income tax in three
policyengine-core branches (ITA 2007 ss. 55B, 55C), and uses_property_allowance
weighs income tax in branches of its own (ITTOIA 2005 s. 783BL), so the two
nest whenever a spouse has property income with finance costs. For any
generated population of couples and singles:

1. Determinism under query order: the election, the Marriage Allowance
   reduction, personal allowances, income tax, the property allowance route,
   the finance-cost reduction, Universal Credit and household net income are
   bit-for-bit the same whichever of them is asked for first, with and without
   a reform to the personal allowance dated to the year.
2. Baseline isolation: a reformed simulation's baseline gives bit-for-bit the
   same election, reduction, allowances and income tax as a simulation with no
   reform, whether the reform or the baseline is computed first, and the
   reform's own results do not depend on that order either.
3. Branches are dropped: computing six years leaves no branch behind.
4. Branches are released: once the election is made, its three branches hold
   no values, though policyengine-core keeps them until the calculations
   under way end, and the simulation keeps its own.
5. Branches hold what the election does not change: none of the inputs to
   income tax the election leaves alone, nor the property allowance route,
   is worked out again in the election's branches, and the receiving branch
   proposes no receipt to anyone but a spouse.
"""

import numpy as np
import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from policyengine_uk import Simulation
from policyengine_uk.utils.aggregate_impact.guard import discard_formula_results
from policyengine_uk.utils.scenario import Scenario
from policyengine_uk.variables.gov.hmrc.income_tax.allowances.makes_marriage_allowance_election import (
    INDEPENDENT_OF_ELECTION,
)

PROPERTY_SETTINGS = settings(
    max_examples=3,
    deadline=None,
    derandomize=True,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.data_too_large],
)
YEARS = [2026, 2027]
ELECTION = "makes_marriage_allowance_election"
OUTPUTS = [
    ELECTION,
    "marriage_allowance_tax_reduction",
    "personal_allowance",
    "income_tax",
    "uses_property_allowance",
    "property_finance_cost_relief",
    "universal_credit",
    "household_net_income",
]
# Each order asks for one output first; the rest follow in list order.
FIRST = [
    ELECTION,
    "universal_credit",
    "income_tax",
    "uses_property_allowance",
    "personal_allowance",
]
BASELINE_OUTPUTS = [
    ELECTION,
    "marriage_allowance_transferable_amount",
    "marriage_allowance_tax_reduction",
    "personal_allowance",
    "income_tax",
]
TENURES = ["RENT_FROM_COUNCIL", "RENT_PRIVATELY", "OWNED_OUTRIGHT"]
REGIONS = ["LONDON", "WALES", "SCOTLAND"]
# A couple who elect every year: 30,000 and 9,000 of earnings, so electing
# costs the lower earner nothing and saves the other 252 (s. 55B). The lower
# earner's property receipts are within the property allowance and carry
# finance costs, so the property route is weighed in branches too.
ELECTING_COUPLE = [
    dict(
        adults=[
            dict(age=40, employment_income=30_000.0),
            dict(
                age=38,
                employment_income=9_000.0,
                property_rental_income=800.0,
                property_income=800.0,
                property_finance_costs=200.0,
            ),
        ],
        married=True,
        children=[4],
        tenure="RENT_PRIVATELY",
        rent=9_000.0,
        region="LONDON",
    )
]


def personal_allowance_reform(year):
    # A 15,000 allowance for this tax year only (a bare year is the UK fiscal
    # year), so the transferable amount is 1,500 (s. 55B(4)(b), (5)).
    return Scenario(
        parameter_changes={
            "gov.hmrc.income_tax.allowances.personal_allowance.amount": {
                str(year): 15_000
            }
        }
    )


def amounts(cap):
    return st.one_of(st.just(0.0), st.floats(0, cap))


@st.composite
def adults(draw):
    adult = dict(
        age=draw(st.integers(18, 80)),
        employment_income=draw(amounts(50_000)),
        savings_interest_income=draw(amounts(10_000)),
        dividend_income=draw(amounts(5_000)),
        property_income=draw(amounts(15_000)),
        property_finance_costs=draw(amounts(10_000)),
    )
    # Gross receipts are the profit plus expenses; with expenses under the
    # 1,000 property allowance, and finance costs, the route is a choice
    # weighed in branches (ITTOIA 2005 s. 783BH, s. 783BL).
    adult["property_rental_income"] = adult["property_income"] + draw(amounts(1_500))
    if adult["age"] >= 67:
        adult["state_pension"] = draw(amounts(15_000))
    return adult


@st.composite
def families(draw):
    return dict(
        adults=[draw(adults()) for _ in range(draw(st.sampled_from([1, 2, 2])))],
        married=draw(st.sampled_from([True, True, False])),
        children=[draw(st.integers(0, 15)) for _ in range(draw(st.integers(0, 2)))],
        tenure=draw(st.sampled_from(TENURES)),
        rent=draw(amounts(15_000)),
        region=draw(st.sampled_from(REGIONS)),
    )


# Small populations: every adult may have property receipts and finance
# costs, so most simulations run both kinds of branch.
populations = st.lists(families(), min_size=1, max_size=3)


def situation(units, years):
    """One simulation holding every family, with the same inputs each year."""
    years = [years] if isinstance(years, int) else years

    def each_year(value):
        return {year: value for year in years}

    people, benunits, households = {}, {}, {}
    for i, unit in enumerate(units):
        names = []
        for j, adult in enumerate(unit["adults"]):
            person = {variable: each_year(value) for variable, value in adult.items()}
            person["is_claimant_or_partner"] = each_year(True)
            people[f"p{i}_{j}"] = person
            names.append(f"p{i}_{j}")
        for k, age in enumerate(unit["children"]):
            people[f"c{i}_{k}"] = {
                "age": each_year(age),
                "is_claimant_or_partner": each_year(False),
            }
            names.append(f"c{i}_{k}")
        benunits[f"b{i}"] = {
            "members": names,
            "is_married": each_year(unit["married"] and len(unit["adults"]) == 2),
        }
        households[f"h{i}"] = {
            "members": names,
            "rent": each_year(unit["rent"]),
            "tenure_type": each_year(unit["tenure"]),
            "region": each_year(unit["region"]),
        }
    return {"people": people, "benunits": benunits, "households": households}


def calculate(simulation, year, variables, first=None):
    order = [first] + [v for v in variables if v != first] if first else variables
    for variable in order:
        simulation.calculate(variable, year)
    return {v: np.asarray(simulation.calculate(v, year)) for v in variables}


def assert_identical(a, b, message):
    for variable in a:
        assert a[variable].dtype == b[variable].dtype, (variable, message)
        assert np.array_equal(a[variable], b[variable]), (variable, message)


@PROPERTY_SETTINGS
@given(
    units=populations,
    year=st.sampled_from(YEARS),
    reformed=st.booleans(),
)
def test_results_do_not_depend_on_query_order(units, year, reformed):
    scenario = personal_allowance_reform(year) if reformed else None
    results = [
        calculate(
            Simulation(situation=situation(units, year), scenario=scenario),
            year,
            OUTPUTS,
            first=first,
        )
        for first in FIRST
    ]
    for first, result in zip(FIRST[1:], results[1:]):
        assert_identical(results[0], result, f"{first} first: {units}")


@PROPERTY_SETTINGS
@given(units=populations, year=st.sampled_from(YEARS))
def test_reform_leaves_the_baseline_unchanged(units, year):
    plain = calculate(
        Simulation(situation=situation(units, year)), year, BASELINE_OUTPUTS
    )
    # Reform first, then its baseline.
    reformed = Simulation(
        situation=situation(units, year), scenario=personal_allowance_reform(year)
    )
    reform_first = calculate(reformed, year, BASELINE_OUTPUTS)
    baseline_second = calculate(reformed.baseline, year, BASELINE_OUTPUTS)
    # Baseline first, then the reform.
    reformed = Simulation(
        situation=situation(units, year), scenario=personal_allowance_reform(year)
    )
    baseline_first = calculate(reformed.baseline, year, BASELINE_OUTPUTS)
    reform_second = calculate(reformed, year, BASELINE_OUTPUTS)
    assert_identical(plain, baseline_second, f"baseline after reform: {units}")
    assert_identical(plain, baseline_first, f"baseline before reform: {units}")
    assert_identical(reform_first, reform_second, f"reform: {units}")
    # The reform reached the simulation: the transferable amount is 10% of
    # 15,000 (s. 55B(4)(b)), and 1,260 in the baseline.
    assert np.all(reform_first["marriage_allowance_transferable_amount"] == 1_500)
    assert np.all(plain["marriage_allowance_transferable_amount"] == 1_260)


def test_no_branch_is_left_after_any_year():
    years = list(range(2025, 2031))
    simulation = Simulation(situation=situation(ELECTING_COUPLE, years))
    before = set(simulation.branches)
    elected = []
    for year in years:
        simulation.calculate("household_net_income", year)
        elected.append(bool(simulation.calculate(ELECTION, year).any()))
        assert set(simulation.branches) == before, (year, list(simulation.branches))
    assert all(elected), elected


def test_the_election_releases_its_branches(monkeypatch):
    # Each branch would otherwise hold its copies of the simulation's arrays,
    # and its own results, until household net income is calculated.
    year = 2026
    simulation = Simulation(situation=situation(ELECTING_COUPLE, year))
    get_branch = type(simulation).get_branch
    made = []

    def recording_get_branch(self, name="branch", clone_system=False):
        branch = get_branch(self, name, clone_system)
        if self is simulation and name.startswith("marriage_allowance_"):
            made.append(branch)
        return branch

    monkeypatch.setattr(type(simulation), "get_branch", recording_get_branch)
    simulation.calculate("household_net_income", year)
    assert simulation.calculate(ELECTION, year).any()
    assert len(made) == 3
    for branch in made:
        assert not any(p._holders for p in branch.populations.values())
        assert not branch._fast_cache
        assert not getattr(branch, "_model_values", {})
    # The simulation keeps the values it calculated before branching.
    assert simulation.get_array("adjusted_net_income", year) is not None


def test_the_branches_do_not_decide_again_what_the_election_holds(monkeypatch):
    # The branches hold the inputs to income tax that the election does not
    # change, and the property allowance route, at the simulation's values.
    # Worked out again in a branch, a choice made upstream (the route, a
    # reform's split of net income, a labour supply response) would be made
    # for the counterfactual the branch represents, and the work repeated.
    # ELECTING_COUPLE's route is itself weighed in branches.
    year = 2026
    simulation = Simulation(situation=situation(ELECTING_COUPLE, year))
    run_formula = type(simulation)._run_formula
    ran = []

    def recording_run_formula(self, variable, population, period):
        if period.unit == "year" and period.start.year == year:
            ran.append((self.branch_name, variable.name))
        return run_formula(self, variable, population, period)

    monkeypatch.setattr(type(simulation), "_run_formula", recording_run_formula)
    simulation.calculate("household_net_income", year)
    assert simulation.calculate(ELECTION, year).any()
    # The route was weighed in branches before the election, so its inputs
    # were set after values a branch would otherwise keep.
    assert any(branch.startswith("property_allowance_") for branch, _ in ran)
    in_branches = {
        name for branch, name in ran if branch.startswith("marriage_allowance_")
    }
    assert "personal_allowance" in in_branches
    held = set(INDEPENDENT_OF_ELECTION) | {"uses_property_allowance"}
    # What the branches must hold whatever the list says.
    assert {
        "employment_income",
        "net_income",
        "adjusted_net_income",
        "taxable_property_income",
        "uses_property_allowance",
    } <= held
    assert not in_branches & held, sorted(in_branches & held)


def test_the_receiving_branch_proposes_nothing_to_children(monkeypatch):
    # Only a spouse or civil partner can gain (s. 55C(1)(a)). ELECTING_COUPLE
    # has a child, who would otherwise be proposed both spouses' amounts.
    year = 2026
    simulation = Simulation(situation=situation(ELECTING_COUPLE, year))
    set_input = type(simulation).set_input
    proposed = []

    def recording_set_input(self, variable_name, period, value):
        if variable_name == "marriage_allowance_if_income_conditions_met" and (
            self.branch_name.startswith("marriage_allowance_")
        ):
            proposed.append(np.asarray(value))
        return set_input(self, variable_name, period, value)

    monkeypatch.setattr(type(simulation), "set_input", recording_set_input)
    simulation.calculate(ELECTION, year)
    spouse = np.asarray(simulation.calculate("is_marriage_allowance_spouse", year))
    assert not spouse.all()
    assert proposed
    assert all(np.all(values[~spouse] == 0) for values in proposed)
    assert any(np.any(values[spouse] > 0) for values in proposed)


@pytest.mark.parametrize(
    "tax", ["income_tax", "income_tax_before_winter_fuel_payment_charge"]
)
def test_final_tax_input_does_not_change_the_election_or_capital_gains_tax(tax):
    # A tax override is an accounting perturbation, not an economic change.
    # Private election counterfactuals must still compare formula tax before
    # the winter fuel payment charge, while the caller's supplied tax remains
    # authoritative in the real sim.
    units = [
        dict(
            adults=[
                dict(age=40, employment_income=20_000.0, capital_gains=50_000.0),
                dict(age=38, employment_income=20_000.0, capital_gains=50_000.0),
            ],
            married=True,
            children=[],
            tenure="OWNED_OUTRIGHT",
            rent=0.0,
            region="LONDON",
        )
    ]
    year = 2026
    simulation = Simulation(situation=situation(units, year))
    variables = [ELECTION, "personal_allowance", "capital_gains_tax"]
    before = {name: simulation.calculate(name, year).copy() for name in variables}
    assert not before[ELECTION].any()
    supplied_tax = simulation.calculate(tax, year).copy() + 1
    branches = set(simulation.branches)
    assert discard_formula_results(simulation)
    simulation.set_input(tax, year, supplied_tax)
    after = calculate(simulation, year, variables)
    assert_identical(before, after, f"only {tax} was overridden")
    np.testing.assert_array_equal(simulation.calculate(tax, year), supplied_tax)
    assert set(simulation.branches) == branches


@pytest.mark.parametrize(
    "earnings, election, reductions, after_tax",
    [
        (12_000, [False, True], [252, 234], [0, 138]),
        (12_310, [False, False], [0, 300], [186, 0]),
    ],
)
def test_the_election_uses_the_step_6_saving_after_all_reductions(
    earnings, election, reductions, after_tax
):
    year = 2026
    units = [
        dict(
            ELECTING_COUPLE[0],
            children=[],
            adults=[
                dict(
                    age=40,
                    employment_income=13_000,
                    property_income=2_000,
                    property_rental_income=2_000,
                    property_finance_costs=1_500,
                    uses_property_allowance=False,
                ),
                dict(age=38, employment_income=earnings),
            ],
        )
    ]
    simulation = Simulation(situation=situation(units, year))
    income_tax = simulation.tax_benefit_system.parameters.gov.hmrc.income_tax
    income_tax.step_6_tax_reductions.update(
        period=str(year),
        value=["marriage_allowance_tax_reduction", "property_finance_cost_relief"],
    )
    # Step 5 tax is £486. The finance-cost reduction alone is £300, so
    # Marriage Allowance can save only £186 overall whatever the order
    # (ITA 2007 ss. 27 and 29). The transferor pays £138 or £200 on the cut.
    np.testing.assert_array_equal(simulation.calculate(ELECTION, year), election)
    np.testing.assert_allclose(
        simulation.calculate("income_tax", year), after_tax, atol=0.01
    )
    for name, amount in zip(
        ("marriage_allowance_tax_reduction", "property_finance_cost_relief"), reductions
    ):
        np.testing.assert_allclose(
            simulation.calculate(name, year), [amount, 0], atol=0.01
        )


def test_removing_the_step_6_reduction_stops_the_automatic_election():
    year = 2026
    simulation = Simulation(situation=situation(ELECTING_COUPLE, year))
    step_6 = simulation.tax_benefit_system.parameters.gov.hmrc.income_tax.step_6_tax_reductions
    step_6.update(
        period=str(year),
        value=[
            name
            for name in step_6(str(year))
            if name != "marriage_allowance_tax_reduction"
        ],
    )
    np.testing.assert_array_equal(
        simulation.calculate(ELECTION, year), [False, False, False]
    )
    np.testing.assert_allclose(
        simulation.calculate("income_tax", year), [3486, 0, 0], atol=0.01
    )

    # A supplied election still cuts the transferor's allowance. There is
    # no reduction for the allocation search to weigh under this reform.
    simulation.set_input(ELECTION, year, [False, True, False])
    np.testing.assert_allclose(
        simulation.calculate("personal_allowance", year),
        [12570, 11310, 12570],
        atol=0.01,
    )
    np.testing.assert_array_equal(
        simulation.calculate("marriage_allowance_reduction_at_stake", year), [0, 0, 0]
    )

    step_6.update(period=str(year), value=[])
    simulation.reset_calculations()
    np.testing.assert_allclose(
        simulation.calculate("income_tax", year), [3486, 0, 0], atol=0.01
    )
    np.testing.assert_allclose(
        simulation.calculate("uc_income_tax_on_earnings", year), [3486, 0, 0], atol=0.01
    )
