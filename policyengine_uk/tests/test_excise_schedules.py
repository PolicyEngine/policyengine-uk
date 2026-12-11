"""Fiscal-year segmentation and Scenario integration for household excise duties."""

import ast
from pathlib import Path
from types import SimpleNamespace

import pytest
from policyengine_core.parameters import ParameterNode
from policyengine_core.periods import ETERNITY
from policyengine_core.tracers import FullTracer, TracingParameterNode

import policyengine_uk
from policyengine_uk import CountryTaxBenefitSystem, Microsimulation, Simulation
from policyengine_uk.model_api import Scenario
from policyengine_uk.utils.excise import fiscal_year_segments


def test_segment_weights_include_budget_day_time_and_leap_day():
    """The FY2023 denominator is 366; 22 November changes at 6pm."""
    node = ParameterNode(
        "rates",
        data={
            "rate": {
                "values": {
                    "2023-04-06": 1,
                    "2023-11-22": {
                        "value": 2,
                        "metadata": {"effective_time": "18:00:00"},
                    },
                }
            }
        },
    )
    segments = list(fiscal_year_segments(node, 2023))
    assert [rates.rate for rates, share in segments] == [1, 2]
    assert [share for rates, share in segments] == pytest.approx(
        [230.75 / 366, 135.25 / 366]
    )


def test_segments_of_a_traced_node_match_the_node():
    """A traced calculation hands formulas core's tracing view of a node,
    which is not a ParameterNode (#2974)."""
    node = ParameterNode(
        "rates",
        data={
            "rate": {"values": {"2023-04-06": 1, "2023-11-22": 2}},
            "minimum": {"values": {"2023-04-06": 5}},
        },
    )
    traced = TracingParameterNode(node, FullTracer(), "default")
    assert list(fiscal_year_segments(traced, 2023)) == list(
        fiscal_year_segments(node, 2023)
    )


def test_segments_read_leaves_through_traced_views():
    """A mapping of traced leaves, or of a traced node's children joined with a
    traced leaf, segments as the node does. A leaf read by name from a traced
    node is itself a tracing view, not a Parameter."""
    node = ParameterNode(
        "rates",
        data={
            "rate": {"values": {"2023-04-06": 1, "2023-11-22": 2}},
            "switch": {"values": {"2023-04-06": False, "2024-01-01": True}},
        },
    )
    tracer = FullTracer()
    traced = TracingParameterNode(node, tracer, "default")

    def segments(schedule):
        return [
            (rates.rate, rates.switch, share)
            for rates, share in fiscal_year_segments(schedule, 2023)
        ]

    direct = segments(node)
    assert [(rate, switch) for rate, switch, share in direct] == [
        (1, False),
        (2, False),
        (2, True),
    ]
    tracer.record_calculation_start("duty", "2023")
    schedule = {"rate": traced.rate, "switch": traced.switch}
    assert schedule["rate"].parameter_node is node.rate
    assert not tracer.trees[0].parameters
    assert segments(schedule) == direct
    tracer.record_calculation_end()
    assert [
        (read.name, read.period, read.branch_name, read.value)
        for read in tracer.trees[0].parameters
    ] == [
        ("rates.rate", ETERNITY, "default", None),
        ("rates.switch", ETERNITY, "default", None),
    ]
    assert segments({**traced.children, "switch": traced.switch}) == direct


def test_segments_reject_a_node_in_place_of_a_leaf():
    node = ParameterNode(
        "rates", data={"inner": {"rate": {"values": {"2023-04-06": 1}}}}
    )
    traced = TracingParameterNode(node, FullTracer(), "default")
    with pytest.raises(TypeError, match="only parameter leaves"):
        list(fiscal_year_segments({"inner": traced.inner}, 2023))
    with pytest.raises(TypeError, match="only parameter leaves"):
        list(fiscal_year_segments(traced, 2023))
    with pytest.raises(TypeError, match="only parameter leaves"):
        list(fiscal_year_segments(node, 2023))


@pytest.mark.parametrize(
    "slot", ["impostor", "node", "traced-node", "empty-scale", "stock-scale"]
)
def test_segments_reject_non_leaf_slots(slot):
    node = ParameterNode(
        "rates",
        data={
            "rate": {"values": {"2023-04-06": 1}},
            "inner": {"values_list": {"brackets": []}},
            "empty_scale": {"brackets": []},
            "stock_scale": {
                "brackets": [
                    {
                        "threshold": {"2023-04-06": 0},
                        "rate": {"2023-04-06": 0.1},
                    }
                ]
            },
        },
    )
    traced = TracingParameterNode(node, FullTracer(), "default")
    parameter = {
        "impostor": SimpleNamespace(values_list=node.rate.values_list),
        "node": node.inner,
        "traced-node": traced.inner,
        "empty-scale": node.empty_scale,
        "stock-scale": node.stock_scale,
    }[slot]
    with pytest.raises(TypeError, match="only parameter leaves"):
        list(fiscal_year_segments({"rate": parameter}, 2023))


# Situation and fiscal year for each variable that reaches fiscal-year segmentation.
SEGMENTED_VARIABLES = {
    "beer_duty": ("transactions", 2026),
    "cider_duty": ("transactions", 2026),
    "sparkling_cider_duty": ("transactions", 2026),
    "wine_duty": ("transactions", 2026),
    "spirits_duty": ("transactions", 2026),
    "other_fermented_duty": ("transactions", 2026),
    "tobacco_duty": ("transactions", 2026),
    "machine_games_duty": ("transactions", 2026),
    "bingo_duty": ("transactions", 2025),
    "general_betting_duty": ("transactions", 2026),
    "lottery_duty": ("transactions", 2026),
    "pool_betting_duty": ("transactions", 2026),
    "remote_gaming_duty": ("transactions", 2026),
    "person_bus_fare_spending": ("transactions", 2026),
    "housing_benefit_specified_or_temporary_accommodation_disregard": (
        "housing_benefit",
        2026,
    ),
    "housing_benefit_applicable_income_disregard": ("housing_benefit", 2026),
    "housing_benefit_childcare_earnings_limit": ("housing_benefit", 2026),
    "housing_benefit_wtc_disregard": ("housing_benefit", 2024),
    "housing_benefit_entitlement": ("housing_benefit", 2026),
    "tv_licence_free_licence_share": ("tv_licence", 2026),
}


@pytest.fixture(scope="module")
def traced_and_untraced(request):
    cases = {
        "transactions": (
            {
                "age": {2025: 30, 2026: 31},
                "bus_pass_eligible": {2026: False},
                "other_local_bus_trips": {2026: 100},
                "local_bus_single_fare_share": {2026: 1},
                "local_bus_uncapped_single_fare": {2026: 4},
            },
            {},
            {
                "region": {2026: "SOUTH_EAST"},
                "beer_litres": {2026: 100},
                "cider_litres": {2026: 100},
                "sparkling_cider_litres": {2026: 100},
                "wine_litres": {2026: 100},
                "spirits_litres": {2026: 100},
                "other_fermented_litres": {2026: 100},
                "cigarettes_per_week": {2026: 20},
                "machine_games_standard_rate_net_takings": {2026: 1_000},
                "machine_games_standard_rate_higher_stake_net_takings": {2026: 500},
                "bingo_net_receipts": {2025: 1_000},
                "land_based_fixed_odds_betting_net_losses": {2026: 1_000},
                "national_lottery_ticket_spending": {2026: 100},
                "pool_betting_net_receipts": {2026: 1_000},
                "remote_gaming_net_losses": {2026: 1_000},
            },
        ),
        "housing_benefit": (
            {
                "age": {2024: 30, 2026: 32},
                "employment_income": {2024: 500, 2026: 6_000},
                "weekly_hours": {2024: 30},
            },
            {
                "working_tax_credit": {2024: 1_000},
                "in_specified_or_temporary_accommodation": {2026: True},
                "benunit_rent": {2026: 10_400},
                "LHA_eligible": {2026: False},
            },
            {},
        ),
        "tv_licence": (
            {"age": {2026: 80}},
            {"pension_credit": {2026: 1_000}},
            {},
        ),
    }
    person, benunit, household = cases[request.param]
    situation = {
        "people": {"person": person},
        "benunits": {"benunit": {"members": ["person"], **benunit}},
        "households": {"household": {"members": ["person"], **household}},
    }
    return Simulation(situation=situation, trace=True), Simulation(situation=situation)


def _import_aliases(tree):
    return {
        alias.asname: alias.name
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom)
        for alias in node.names
        if alias.asname
    }


def _called_names(tree, aliases):
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name):
                names.add(aliases.get(node.func.id, node.func.id))
            elif isinstance(node.func, ast.Attribute):
                names.add(node.func.attr)
    return names


def test_every_segmented_variable_is_listed():
    """List every variable file that calls a fiscal-year segmentation entry point."""
    root = Path(policyengine_uk.__file__).parent
    variables = root / "variables"
    hb_helpers = variables / (
        "gov/dwp/housing_benefit/applicable_income/"
        "housing_benefit_specified_or_temporary_accommodation_disregard.py"
    )
    helper_calls = []
    for path in [*(root / "utils").rglob("*.py"), hb_helpers]:
        tree = ast.parse(path.read_text(), filename=str(path))
        aliases = _import_aliases(tree)
        helper_calls.extend(
            (function.name, _called_names(function, aliases))
            for function in tree.body
            if isinstance(function, (ast.FunctionDef, ast.AsyncFunctionDef))
        )

    entry_points = {"fiscal_year_segments"}
    while True:
        new_helpers = {
            name for name, calls in helper_calls if calls & entry_points
        } - entry_points
        if not new_helpers:
            break
        entry_points.update(new_helpers)

    callers = set()
    for path in variables.rglob("*.py"):
        tree = ast.parse(path.read_text(), filename=str(path))
        if _called_names(tree, _import_aliases(tree)) & entry_points:
            callers.add(path.stem)
    assert callers == set(SEGMENTED_VARIABLES)


@pytest.mark.parametrize(
    "variable,traced_and_untraced,year",
    [
        pytest.param(variable, case, year, id=variable)
        for variable, (case, year) in SEGMENTED_VARIABLES.items()
    ],
    indirect=["traced_and_untraced"],
    scope="module",
)
def test_a_traced_simulation_segments_schedules_as_an_untraced_one(
    traced_and_untraced, variable, year
):
    """Traced segmentation gives the same positive result as untraced segmentation."""
    traced, untraced = traced_and_untraced
    reference = untraced.calculate(variable, year)
    assert (reference > 0).all()
    assert list(traced.calculate(variable, year)) == list(reference)


def test_schedules_keep_statutory_dates_after_parameter_processing():
    """February alcohol and October tobacco changes survive fiscal conversion."""
    system = CountryTaxBenefitSystem()
    alcohol = system.parameters.gov.hmrc.alcohol_duty.rates.beer
    tobacco = system.parameters.gov.hmrc.tobacco_duty.rates.cigarette_specific
    assert alcohol("2026-01-31") == 21.78
    assert alcohol("2026-02-01") == 22.58
    assert tobacco("2026-09-30") == 0.3535
    assert tobacco("2026-10-01") == 0.39409


def simulation(changes, person=None, household=None):
    return Microsimulation(
        situation={
            "people": {"person": {"age": {2026: 40}, **(person or {})}},
            "benunits": {"benunit": {"members": ["person"]}},
            "households": {"household": {"members": ["person"], **(household or {})}},
        },
        scenario=Scenario(parameter_changes=changes),
    )


@pytest.mark.parametrize(
    "changes, household, variable, expected",
    [
        (
            {"gov.hmrc.alcohol_duty.rates.beer": {"2026": 30}},
            {"beer_litres": {2026: 100}, "beer_abv": {2026: 0.05}},
            "alcohol_duty",
            150,
        ),
        (
            {"gov.hmrc.alcohol_duty.rates.draught_other": {"2026": 10}},
            {
                "beer_litres": {2026: 100},
                "beer_abv": {2026: 0.05},
                "beer_draught_share": {2026: 1},
            },
            "alcohol_duty",
            50,
        ),
        (
            {"gov.hmrc.tobacco_duty.rates.cigarette_minimum": {"2026": 1}},
            {
                "cigarettes_per_week": {2026: 20},
                "cigarette_price_per_pack": {2026: 10},
            },
            "tobacco_duty",
            1_040,
        ),
        (
            {"gov.hmrc.fuel_duty.lpg": {"2026": 1}},
            {"lpg_kg": {2026: 1_000}},
            "fuel_duty",
            1_000,
        ),
    ],
)
def test_annual_reform_applies_across_the_full_fiscal_year(
    changes, household, variable, expected
):
    """Reforms name fiscal years and must not revert for January to April."""
    sim = simulation(changes, household=household)
    assert sim.calculate(variable, 2026).values[0] == pytest.approx(expected)


def test_zero_emission_supplement_threshold_reform():
    """Restoring the £40,000 threshold adds the £440 supplement in 2026."""
    person = {
        "car_first_registration_date": {2026: "2025-05-01"},
        "car_fuel_type": {2026: "ELECTRIC"},
        "car_list_price": {2026: 45_000},
    }
    baseline = simulation({}, person=person)
    reform = simulation(
        {
            "gov.dft.vehicle_excise_duty.zero_emission_expensive_car_threshold": {
                "2026": 40_000
            }
        },
        person=person,
    )
    assert baseline.calculate("vehicle_excise_duty", 2026).values[0] == 200
    assert reform.calculate("vehicle_excise_duty", 2026).values[0] == 640


def test_annual_tobacco_override_leaves_adjacent_years_on_law():
    sim = simulation({"gov.hmrc.tobacco_duty.rates.cigarette_minimum": {"2026": 1}})
    node = sim.tax_benefit_system.parameters.gov.hmrc.tobacco_duty.rates
    for year, expected in [
        (2025, (0.44667 * 234.75 + 0.47193 * 130.25) / 365),
        (2026, 1),
        (2027, 0.51875),
    ]:
        result = sum(
            p.cigarette_minimum * weight
            for p, weight in fiscal_year_segments(node, year)
        )
        assert result == pytest.approx(expected)


def test_legacy_bare_year_reform_uses_the_fiscal_year_for_preserved_rates():
    """Existing reform dictionaries must cover January-April of the named FY."""
    sim = Microsimulation(
        situation={
            "people": {"person": {"age": {2026: 40}}},
            "benunits": {"benunit": {"members": ["person"]}},
            "households": {
                "household": {
                    "members": ["person"],
                    "beer_litres": {2026: 100},
                    "beer_abv": {2026: 0.05},
                }
            },
        },
        reform={"gov.hmrc.alcohol_duty.rates.beer": {"2026": 30}},
    )
    assert sim.calculate("alcohol_duty", 2026).values[0] == pytest.approx(150)
