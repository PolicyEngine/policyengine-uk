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
   proposes no receipt to anyone but a spouse. None of the inputs they hold
   is worked out from the election, what its branches set, or the tax it is
   weighed on. A branch fixes the route as an input, as it fixes the
   election it represents, so nothing made from the branch chooses the
   route again. It holds every other value as the simulation does: a copy
   of a value the simulation calculated, mask included, stored under the
   branch's own name as one the branch calculated, or the input the
   simulation was given. So a counterfactual made from the branch works out
   the calculated ones again, as one made from the simulation does. Where
   Core keeps no calculated value, the branch works it out.
6. Branches are made only where a couple could elect: with no spouse whose
   partner would claim and no married couple's allowance, the election makes
   no branch. Each family's election, reduction, allowances and income tax
   are bit-for-bit those it has in a simulation of its own, with take-up
   drawn for each adult.
"""

import numpy as np
import pandas as pd
import pytest
from hypothesis import HealthCheck, example, given, settings
from hypothesis import strategies as st
from policyengine_core.periods import period as as_period

from policyengine_uk import Simulation
from policyengine_uk.data import UKSingleYearDataset
from policyengine_uk.utils.aggregate_impact.guard import discard_formula_results
from policyengine_uk.utils.household_subset import household_subset
from policyengine_uk.utils.scenario import Scenario
from policyengine_uk.utils.supplied_inputs import is_model_value
from policyengine_uk.variables.gov.hmrc.income_tax.allowances.makes_marriage_allowance_election import (
    BRANCH_OUTPUTS,
    COMPARED_TAX,
    INDEPENDENT_OF_ELECTION,
    SETTLED_WITH_ELECTION,
    hold,
    holds,
    same_bits,
    tax_position,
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


@st.composite
def families_with_take_up(draw):
    family = draw(families())
    for adult in family["adults"]:
        adult["would_claim_marriage_allowance"] = draw(st.booleans())
    return family


# A couple whose take-up draws are both false cannot elect, so beside a
# single person or an unmarried couple, a family that alone makes no branch
# sits beside one that does.
populations_with_take_up = st.lists(families_with_take_up(), min_size=2, max_size=3)
NOT_CLAIMING_COUPLE = dict(
    adults=[
        dict(age=40, employment_income=30_000.0, would_claim_marriage_allowance=False),
        dict(age=38, employment_income=9_000.0, would_claim_marriage_allowance=False),
    ],
    married=True,
    children=[],
    tenure="OWNED_OUTRIGHT",
    rent=0.0,
    region="WALES",
)
# One spouse born before 6 April 1935 claims married couple's allowance,
# which rules out the election (s. 55B(2)(d)). The model takes the allowance
# as an input, as the Marriage Allowance YAML tests do.
MARRIED_COUPLES_ALLOWANCE_COUPLE = dict(
    adults=[
        dict(age=93, employment_income=20_000.0, married_couples_allowance=11_270.0),
        dict(age=90, employment_income=9_000.0),
    ],
    married=True,
    children=[],
    tenure="OWNED_OUTRIGHT",
    rent=0.0,
    region="LONDON",
)
SINGLE = dict(
    adults=[dict(age=30, employment_income=20_000.0)],
    married=False,
    children=[],
    tenure="RENT_PRIVATELY",
    rent=6_000.0,
    region="SCOTLAND",
)
ALONE_OUTPUTS = [
    ELECTION,
    "marriage_allowance_tax_reduction",
    "personal_allowance",
    "income_tax",
]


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


@pytest.fixture(scope="module")
def election_population(cloned_uk_tax_benefit_system):
    # Only the recipient would claim, so the donor alone brings both
    # spouses into the comparison. Neither other household can elect.
    inputs = situation([SINGLE, *ELECTING_COUPLE, NOT_CLAIMING_COUPLE], 2026)
    inputs["people"]["p1_1"]["would_claim_marriage_allowance"] = {2026: False}
    return Simulation(situation=inputs)


def assert_subset_matches_full_branches(full, year, outside):
    # Fix the property route so each simulation makes just three branches.
    full.set_input("uses_property_allowance", year, np.zeros(full.persons.count, bool))
    small = full.clone(clone_tax_benefit_system=False)
    outputs = [ELECTION, "income_tax", "marriage_allowance", *BRANCH_OUTPUTS]
    namespace = full.tax_benefit_system.variables[ELECTION].get_formula().__globals__
    with pytest.MonkeyPatch.context() as patch:
        patch.setitem(
            namespace,
            "household_subset",
            lambda sim, name, people: household_subset(sim, name, np.ones_like(people)),
        )
        expected = {name: full.calculate(name, year) for name in outputs}
    branches = []
    get_branch = Simulation.get_branch

    def record(self, name="branch", *args, **kwargs):
        branch = get_branch(self, name, *args, **kwargs)
        if name.startswith("marriage_allowance_") and (
            self is small or getattr(self, "parent_branch", None) is small
        ):
            branches.append(set(branch.populations["person"].ids))
        return branch

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(Simulation, "get_branch", record)
        actual = {name: small.calculate(name, year) for name in outputs}
    assert len(branches) == 3
    ids = np.asarray(full.populations["person"].ids)
    electors = expected[ELECTION]
    recipients = expected["marriage_allowance"] > 0
    assert electors.any() and recipients.any()
    affected = electors | recipients
    for kept in branches:
        assert set(ids[affected]) <= kept
        assert kept.isdisjoint(ids[outside])
    for name in outputs:
        assert same_bits(actual[name], expected[name]), name


def test_election_subset_matches_full_branches(election_population):
    full = election_population.clone(clone_tax_benefit_system=False)
    assert_subset_matches_full_branches(full, 2026, outside=[0, 4, 5])


@pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
@PROPERTY_SETTINGS
@given(unit=families_with_take_up(), year=st.sampled_from(YEARS))
@example(unit=NOT_CLAIMING_COUPLE, year=2027)
@example(unit=ELECTING_COUPLE[0], year=2026)
def test_election_subset_matches_full_branches_with_varied_take_up(unit, year):
    # A single person stays outside and a known elector keeps the comparison active.
    inputs = situation([SINGLE, unit, *ELECTING_COUPLE], year)
    assert_subset_matches_full_branches(Simulation(situation=inputs), year, outside=[0])


def test_non_electing_households_keep_parent_outputs(election_population):
    year = 2026
    simulation = election_population.clone(clone_tax_benefit_system=False)
    # A supplied tax is authoritative on the parent only.
    simulation.set_input(COMPARED_TAX, year, np.arange(1, 7, dtype=np.float32))
    other = simulation.clone(clone_tax_benefit_system=False)
    other.set_input(ELECTION, year, np.zeros(6, bool))
    assert simulation.calculate(ELECTION, year).any()
    outside = [0, 4, 5]
    for name in BRANCH_OUTPUTS:
        expected = other.calculate(name, year)[outside]
        assert same_bits(simulation.calculate(name, year)[outside], expected), name


def test_election_branches_keep_other_benefit_units_and_years(monkeypatch):
    inputs = situation([SINGLE, *ELECTING_COUPLE, SINGLE], YEARS)
    homes = inputs["households"]
    homes["h1"]["members"] = homes["h1"]["members"] + homes.pop("h2")["members"]
    inputs["people"]["p2_0"]["employment_income"][2027] = 42_000
    simulation = Simulation(situation=inputs, scenario=personal_allowance_reform(2027))
    simulation.set_input("uses_property_allowance", 2026, np.zeros(5, bool))
    get_branch = Simulation.get_branch
    checked = []

    def check(self, name="branch", *args, **kwargs):
        branch = get_branch(self, name, *args, **kwargs)
        if name.startswith("marriage_allowance_"):
            checked.append(name)
            assert branch.tax_benefit_system is simulation.tax_benefit_system
            assert branch.populations["household"].members_entity_id.tolist() == [0] * 4
            units = branch.populations["benunit"].members_entity_id
            assert units.tolist() == [0, 0, 0, 1]
            pay = branch.get_array("employment_income_before_lsr", 2027)
            assert pay.tolist() == [
                30_000,
                9_000,
                0,
                42_000,
            ]
        return branch

    monkeypatch.setattr(Simulation, "get_branch", check)
    assert simulation.calculate(ELECTION, 2026).tolist() == [
        False,
        False,
        True,
        False,
        False,
    ]
    assert len(checked) == 3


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


# What the election's branches set or weigh, and what follows from it.
ELECTION_DEPENDENT = {
    ELECTION,
    "marriage_allowance_relinquished",
    "marriage_allowance_if_income_conditions_met",
    "marriage_allowance",
    "marriage_allowance_tax_reduction",
    "personal_allowance",
    "allowances",
    "income_tax",
    "income_tax_before_winter_fuel_payment_charge",
    "income_tax_pre_charges",
}
PENSIONER_COUPLE = dict(
    adults=[
        dict(age=72, private_pension_income=14_000.0, savings_interest_income=2_000.0),
        dict(age=69, dividend_income=3_000.0, property_rental_income=4_000.0),
    ],
    married=True,
    children=[],
    tenure="OWNED_OUTRIGHT",
    rent=0.0,
    region="SCOTLAND",
)
TRADER = dict(
    adults=[dict(age=45, self_employment_income=28_000.0, employment_income=6_000.0)],
    married=False,
    children=[1],
    tenure="RENT_PRIVATELY",
    rent=8_000.0,
    region="WALES",
)


def test_what_the_branches_hold_is_worked_out_without_the_election(monkeypatch):
    # The branches hold these inputs at the simulation's values, so none of
    # them may read the election, what its branches set or the tax it is
    # weighed on. The property allowance route is held too: it weighs the
    # election in branches of its own (ITTOIA 2005 s. 783BL), and is settled
    # first, so what those branches read does not count.
    year = 2026
    units = [ELECTING_COUPLE[0], PENSIONER_COUPLE, TRADER]
    simulation = Simulation(situation=situation(units, year))
    calculate = type(simulation).calculate
    read = set()

    def recording(self, variable_name=None, period=None, *args, **kwargs):
        if self is simulation:
            read.add(variable_name)
        return calculate(self, variable_name, period, *args, **kwargs)

    monkeypatch.setattr(type(simulation), "calculate", recording)
    held = INDEPENDENT_OF_ELECTION + ["uses_property_allowance"]
    for variable in held:
        simulation.calculate(variable, year)
    assert set(held) <= read
    assert not read & ELECTION_DEPENDENT, sorted(read & ELECTION_DEPENDENT)


HELD = INDEPENDENT_OF_ELECTION + ["uses_property_allowance"]


def test_each_branch_holds_the_simulations_values_as_it_holds_them(monkeypatch):
    # ELECTING_COUPLE's property route is weighed in branches before the
    # election, so the inputs each election branch sets drop values it would
    # otherwise share with the simulation it is made from. Whatever was
    # dropped, each branch fixes the route as a model value and holds every
    # other value as that simulation does: a value it calculated as a copy
    # the branch calculated, under the branch's own name, and an input as
    # that input. A counterfactual made from the branch with earnings set to
    # nil then works out every calculated one again. The route's branches
    # (of a household subset) make election branches of their own, which are
    # checked against their own parent.
    year = 2026
    when = as_period(year)
    simulation = Simulation(situation=situation([ELECTING_COUPLE[0], TRADER], year))
    calculate = type(simulation).calculate
    inspected = {}

    def inspect(branch):
        parent = branch.parent_branch
        direct = parent is simulation or (
            parent.branch_name == "electing_households"
            and parent.parent_branch is simulation
        )
        calculated = set()
        for variable in HELD:
            value = parent.get_array(variable, when)
            holder = branch.get_holder(variable)
            if value is None:
                # policyengine-core keeps no default a simulation's input
                # falls back to for a period without a value, so a later
                # input for an earlier period still takes effect. The branch
                # holds what the simulation works out, as one it calculated.
                value = parent.calculate(variable, when)
                assert holds(branch, variable, when, value), variable
                assert holder.is_derived(when, branch.branch_name), variable
                calculated.add(variable)
                continue
            assert holds(branch, variable, when, value), variable
            if variable in SETTLED_WITH_ELECTION:
                # An input: the model's own value where the simulation
                # calculated it. In the route's branches the route is
                # already an input, which stays as it is.
                if direct:
                    assert is_model_value(
                        branch, variable, when, branch.get_array(variable, when)
                    ), variable
                assert not holder.is_derived(when, branch.branch_name), variable
            elif parent.get_holder(variable).is_derived(when, parent.branch_name):
                assert holder._branch_storing(when, branch.branch_name) == (
                    branch.branch_name
                ), variable
                assert holder.is_derived(when, branch.branch_name), variable
                calculated.add(variable)
            else:
                assert not holder.is_derived(when, branch.branch_name), variable
            if holder._branch_storing(when, branch.branch_name) == branch.branch_name:
                # A copy: a formula writing into the branch's array leaves
                # the simulation's alone.
                assert not np.shares_memory(
                    np.ma.getdata(branch.get_array(variable, when)),
                    np.ma.getdata(value),
                ), variable
        counterfactual = branch.get_branch("nil_earnings")
        try:
            count = counterfactual.populations["person"].count
            counterfactual.set_input("employment_income", when, np.zeros(count))
            # Earnings are the input the counterfactual sets.
            kept = {
                variable
                for variable in calculated - {"employment_income"}
                if counterfactual.get_array(variable, when) is not None
            }
            route = counterfactual.get_array("uses_property_allowance", when)
        finally:
            del branch.branches["nil_earnings"]
        inspected[id(branch)] = (
            branch.branch_name,
            direct,
            calculated,
            kept,
            route is not None,
        )

    def inspecting(self, variable_name=None, period=None, *args, **kwargs):
        # A branch's first calculation follows hold().
        if self.branch_name.startswith("marriage_allowance_") and (
            id(self) not in inspected
        ):
            inspect(self)
        return calculate(self, variable_name, period, *args, **kwargs)

    monkeypatch.setattr(type(simulation), "calculate", inspecting)
    assert simulation.calculate(ELECTION, year).any()
    monkeypatch.undo()
    of_the_simulation = [v for v in inspected.values() if v[1]]
    assert len(of_the_simulation) == 3, [v[0] for v in inspected.values()]
    for name, _, calculated, _, _ in of_the_simulation:
        assert {"net_income", "adjusted_net_income"} <= calculated, name
    for name, _, calculated, kept, route_kept in inspected.values():
        assert not kept, (name, sorted(kept))
        assert route_kept, name


def test_a_branch_works_out_what_core_does_not_keep():
    # With the cache turned off for net income, neither the simulation nor
    # the branch keeps a calculated value of it, so hold() stores nothing
    # and the branch works it out as the simulation does.
    year = 2026
    simulation = Simulation(situation=situation(ELECTING_COUPLE, year))
    system = simulation.tax_benefit_system
    had = "cache_blacklist" in vars(system)
    before = vars(system).get("cache_blacklist")
    simulation.opt_out_cache = True
    system.cache_blacklist = {"net_income"}
    try:
        net_income = simulation.calculate("net_income", year)
        age = simulation.calculate("age", year)
        branch = simulation.get_branch("not_keeping")
        hold(branch, year, {"net_income": net_income, "age": age})
        assert branch.get_array("net_income", year) is None
        assert holds(branch, "age", year, age)
        assert np.array_equal(branch.calculate("net_income", year), net_income)
    finally:
        if had:
            system.cache_blacklist = before
        else:
            del system.cache_blacklist
        simulation.branches.pop("not_keeping", None)


def test_hold_refuses_a_branch_with_other_values():
    # Core does not store over an input the branch reads.
    year = 2026
    simulation = Simulation(situation=situation(ELECTING_COUPLE, year))
    net_income = simulation.calculate("net_income", year)
    branch = simulation.get_branch("other_values")
    try:
        branch.set_input("net_income", year, net_income + 1)
        with pytest.raises(ValueError, match="net_income"):
            hold(branch, year, {"net_income": net_income})
    finally:
        del simulation.branches["other_values"]


def test_hold_keeps_a_mask():
    year = 2026
    simulation = Simulation(situation=situation(ELECTING_COUPLE, year))
    count = simulation.populations["person"].count
    masked = np.ma.array(
        np.arange(count, dtype=np.float32), mask=np.arange(count) % 2 == 1
    )
    branch = simulation.get_branch("masking")
    try:
        hold(branch, year, {"CB_HITC": masked})
        stored = branch.get_array("CB_HITC", year)
        assert np.array_equal(np.ma.getmaskarray(stored), np.ma.getmaskarray(masked))
        assert holds(branch, "CB_HITC", year, masked)
        assert not holds(branch, "CB_HITC", year, np.ma.getdata(masked))
        # A copy of the mask too: unmasking the branch's entry leaves the
        # simulation's masked.
        assert not np.shares_memory(np.ma.getmaskarray(stored), masked.mask)
        assert not np.shares_memory(np.ma.getdata(stored), np.ma.getdata(masked))
    finally:
        del simulation.branches["masking"]


class StoredArrays:
    """A branch reduced to what holds() reads: its stored arrays."""

    def __init__(self, arrays):
        self.arrays = dict(arrays)

    def get_array(self, variable, period):
        return self.arrays.get(variable)


def test_holds_compares_bits():
    # One unit in the last place, the sign of zero, a type of the same width,
    # a shape with the same bytes and a mask each make another value. The
    # same NaN is the same value.
    one = np.array([1.0], dtype=np.float32)
    nan = np.array([np.nan], dtype=np.float32)
    cases = {
        "same": (one, one.copy(), True),
        "nan": (nan, nan.copy(), True),
        "ulp": (one, np.nextafter(one, np.float32(2)), False),
        "zero": (np.zeros(1, np.float32), np.array([-0.0], np.float32), False),
        "type": (np.zeros(1, np.int32), np.zeros(1, np.float32), False),
        "shape": (np.array([[1.0]], np.float32), one.copy(), False),
        "missing": (None, one.copy(), False),
        "masked": (np.ma.array(one, mask=[True]), np.ma.array(one, mask=[True]), True),
        "mask": (np.ma.array(one, mask=[True]), one.copy(), False),
    }
    branch = StoredArrays(
        {name: stored for name, (stored, _, _) in cases.items() if stored is not None}
    )
    for name, (_, value, expected) in cases.items():
        assert bool(holds(branch, name, 2026, value)) == expected, name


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


def test_no_branch_is_made_where_no_couple_could_elect(monkeypatch):
    # The couple's partners would not claim, the older couple claims married
    # couple's allowance, and the single person has no spouse, so nobody can
    # elect and the election makes no branch. With the electing couple added,
    # it makes its branches (and the property route's branches weigh the
    # election in branches of their own).
    year = 2026
    get_branch = type(Simulation(situation=situation([SINGLE], year))).get_branch
    made = []

    def recording_get_branch(self, name="branch", clone_system=False):
        if name.startswith("marriage_allowance_"):
            made.append(name)
        return get_branch(self, name, clone_system)

    for units, could_elect in [
        ([NOT_CLAIMING_COUPLE, MARRIED_COUPLES_ALLOWANCE_COUPLE, SINGLE], False),
        ([NOT_CLAIMING_COUPLE, ELECTING_COUPLE[0], SINGLE], True),
    ]:
        made.clear()
        simulation = Simulation(situation=situation(units, year))
        monkeypatch.setattr(type(simulation), "get_branch", recording_get_branch)
        simulation.calculate(ELECTION, year)
        monkeypatch.undo()
        if MARRIED_COUPLES_ALLOWANCE_COUPLE in units:
            # The older couple (the third and fourth people) claims married
            # couple's allowance, and each spouse could give up an amount, so
            # only that claim rules them out.
            claims = simulation.calculate("married_couples_allowance", year)
            transferable = simulation.calculate(
                "marriage_allowance_transferable_amount", year
            )
            take_up = simulation.calculate("would_claim_marriage_allowance", year)
            assert claims[2:4].sum() > 0 and np.all(transferable[2:4] > 0)
            assert np.all(take_up[2:4])
        assert bool(made) == could_elect, made
        elected = np.asarray(simulation.calculate(ELECTION, year))
        assert elected.sum() == int(could_elect)


@PROPERTY_SETTINGS
@given(units=populations_with_take_up, year=st.sampled_from(YEARS))
@example(
    units=[
        NOT_CLAIMING_COUPLE,
        ELECTING_COUPLE[0],
        MARRIED_COUPLES_ALLOWANCE_COUPLE,
        SINGLE,
    ],
    year=2026,
)
def test_each_family_elects_as_it_would_alone(units, year):
    together = calculate(
        Simulation(situation=situation(units, year)), year, ALONE_OUTPUTS
    )
    start = 0
    for unit in units:
        alone = calculate(
            Simulation(situation=situation([unit], year)), year, ALONE_OUTPUTS
        )
        size = len(unit["adults"]) + len(unit["children"])
        for variable in ALONE_OUTPUTS:
            assert np.array_equal(
                together[variable][start : start + size], alone[variable]
            ), (variable, unit)
        start += size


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


@pytest.mark.parametrize(
    "fail_on",
    (None, COMPARED_TAX, BRANCH_OUTPUTS[-1]),
    ids=("all-outputs", "first-output-error", "last-output-error"),
)
def test_inactive_private_tax_position_keeps_held_values_until_disposal(
    monkeypatch, fail_on
):
    dataset = UKSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": [1],
                "person_benunit_id": [1],
                "person_household_id": [1],
                "age": [40.0],
                "employment_income": [0.0],
                "is_claimant_or_partner": [True],
                "child_benefit_reported": [111.0],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": [1]}),
        household=pd.DataFrame(
            {
                "household_id": [1],
                "household_weight": [1.0],
                "region": ["LONDON"],
                "tenure_type": ["OWNED_OUTRIGHT"],
                "rent": [0.0],
                "council_tax": [0.0],
            }
        ),
        fiscal_year=2025,
    )
    simulation = Simulation(
        dataset=dataset,
        reform={
            "gov.contrib.policyengine.disable_simulated_benefits": {
                "2026-04-06.2027-04-05": True
            }
        },
    )
    assert simulation._reported_benefit_inputs
    when = as_period(2025)
    held = {
        "net_income": np.array([1_234.0], dtype=np.float32),
        "adjusted_net_income": np.array([2_345.0], dtype=np.float32),
    }
    # Controlled counterfactual constants, not expected statutory amounts.
    for variable, value in held.items():
        simulation.get_holder(variable).put_in_cache(
            value.copy(), when, simulation.branch_name, derived=True
        )
    inputs = simulation.to_input_dataframe().copy(deep=True)
    branches = simulation.branches.copy()
    get_branch = type(simulation).get_branch
    run_formula = type(simulation)._run_formula
    made, read = [], []

    class ComparisonError(Exception):
        pass

    failure = ComparisonError("controlled private comparison failure")

    def recording_get_branch(self, name="branch", clone_system=False):
        branch = get_branch(self, name, clone_system)
        if self is simulation and name.startswith("held_comparison"):
            made.append(branch)
        return branch

    def inspect_output(self, variable, population, period):
        if made and self is made[0] and variable.name in BRANCH_OUTPUTS:
            # This runs after the real calculate() has selected the period's
            # reported-input view. Stop at the first erased constant, without
            # invoking the full tax/election solver to rediscover its value.
            read.append(variable.name)
            for name, value in held.items():
                assert holds(self, name, period, value), (variable.name, name)
                assert self.get_holder(name).is_derived(period, self.branch_name)
            if variable.name == fail_on:
                raise failure
            return np.zeros(population.count, dtype=variable.dtype)
        return run_formula(self, variable, population, period)

    monkeypatch.setattr(type(simulation), "get_branch", recording_get_branch)
    monkeypatch.setattr(type(simulation), "_run_formula", inspect_output)
    try:
        if fail_on is not None:
            with pytest.raises(ComparisonError) as caught:
                tax_position(
                    simulation, "held_comparison", when, np.array([23.0]), held
                )
            assert caught.value is failure
            assert read == BRANCH_OUTPUTS[: BRANCH_OUTPUTS.index(fail_on) + 1]
        else:
            result = tax_position(
                simulation, "held_comparison", when, np.array([23.0]), held
            )
            assert read == BRANCH_OUTPUTS
            assert list(result) == BRANCH_OUTPUTS
            assert all(np.array_equal(value, [0]) for value in result.values())
    finally:
        assert len(made) == 1
        assert simulation.branches.keys() == branches.keys()
        assert all(
            simulation.branches[name] is branch for name, branch in branches.items()
        )
        branch = made[0]
        assert not any(
            population._holders for population in branch.populations.values()
        )
        assert not branch._fast_cache
        assert not getattr(branch, "_model_values", {})
        for name, value in held.items():
            np.testing.assert_array_equal(simulation.get_array(name, when), value)
        np.testing.assert_array_equal(
            simulation.calculate("child_benefit", 2026), [111]
        )
        pd.testing.assert_frame_equal(simulation.to_input_dataframe(), inputs)
