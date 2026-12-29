"""Fiscal-year segmentation and Scenario integration for household excise duties."""

import ast
from collections import defaultdict
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from policyengine_core.parameters import Parameter, ParameterNode
from policyengine_core.periods import ETERNITY
from policyengine_core.tracers import FullTracer, TracingParameterNode

import policyengine_uk
from policyengine_uk import CountryTaxBenefitSystem, Microsimulation, Simulation
from policyengine_uk.model_api import Scenario
from policyengine_uk.utils.excise import fiscal_year_segments


def test_update_without_a_start_applies_to_the_whole_fiscal_year():
    rate = Parameter("rate", data={"2025-01-01": 1})
    rate.update(value=2)

    for year in (2024, 2025):
        segments = fiscal_year_segments({"rate": rate}, year)
        assert [(rates.rate, share) for rates, share in segments] == [(2, 1.0)]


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
    """Check that the segmenter accepts mappings of traced leaves and mappings
    that mix plain and traced leaves. Core returns a tracing view when a
    formula reads an undated leaf by name."""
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
    "slot",
    [
        "impostor",
        "spoofed-parameter",
        "node",
        "traced-node",
        "empty-scale",
        "stock-scale",
    ],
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
    parameters = {
        "impostor": (SimpleNamespace(values_list=node.rate.values_list),),
        "spoofed-parameter": (Mock(spec=Parameter, values_list=node.rate.values_list),),
        "node": (node.inner,),
        "traced-node": (traced.inner,),
        "empty-scale": (node.empty_scale,),
        "stock-scale": (node.stock_scale, traced.stock_scale),
    }[slot]
    for parameter in parameters:
        with pytest.raises(TypeError, match="only parameter leaves"):
            list(fiscal_year_segments({"rate": parameter}, 2023))


# Situation and fiscal year for each variable that reaches fiscal-year segmentation.
SEGMENTED_VARIABLES = {
    "beer_duty": ("transactions", 2025),
    "cider_duty": ("transactions", 2025),
    "sparkling_cider_duty": ("transactions", 2025),
    "wine_duty": ("transactions", 2025),
    "spirits_duty": ("transactions", 2025),
    "other_fermented_duty": ("transactions", 2025),
    "tobacco_duty": ("transactions", 2026),
    "firm_alcohol_duty": ("firm", 2025),
    "firm_tobacco_duty": ("firm", 2026),
    "firm_general_betting_duty": ("firm", 2026),
    "firm_lottery_duty": ("firm", 2026),
    "firm_machine_games_duty": ("firm", 2026),
    "firm_pool_betting_duty": ("firm", 2026),
    "firm_remote_gaming_duty": ("firm", 2025),
    "firm_bingo_duty": ("firm", 2025),
    "firm_vaping_products_duty": ("firm", 2026),
    "firm_immigration_skills_charge": ("firm", 2025),
    "firm_carbon_border_adjustment_mechanism": ("firm", 2026),
    "machine_games_duty": ("transactions", 2026),
    "bingo_duty": ("bingo", 2025),
    "general_betting_duty": ("transactions", 2026),
    "lottery_duty": ("transactions", 2026),
    "pool_betting_duty": ("transactions", 2026),
    "remote_gaming_duty": ("transactions", 2025),
    "person_bus_fare_spending": ("transactions", 2026),
    "housing_benefit_specified_or_temporary_accommodation_disregard": (
        "housing_benefit",
        2026,
    ),
    "housing_benefit_applicable_income_disregard": ("housing_benefit", 2026),
    "housing_benefit_childcare_earnings_limit": ("housing_benefit", 2026),
    "housing_benefit_wtc_disregard": ("working_tax_credit", 2026),
    "housing_benefit_entitlement": ("housing_benefit", 2026),
    "tv_licence_free_licence_share": ("tv_licence", 2020),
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
                "beer_litres": {2025: 100},
                "beer_abv": {2025: 0.05},
                "cider_litres": {2025: 100},
                "cider_abv": {2025: 0.05},
                "sparkling_cider_litres": {2025: 100},
                "sparkling_cider_abv": {2025: 0.05},
                "wine_litres": {2025: 100},
                "wine_abv": {2025: 0.12},
                "spirits_litres": {2025: 100},
                "spirits_abv": {2025: 0.4},
                "other_fermented_litres": {2025: 100},
                "other_fermented_abv": {2025: 0.07},
                "cigarettes_per_week": {2026: 20},
                "cigarette_price_per_pack": {2026: 10},
                "machine_games_standard_rate_net_takings": {2026: 1_000},
                "machine_games_standard_rate_higher_stake_net_takings": {2026: 500},
                "remote_other_betting_net_losses": {2026: 1_000},
                "national_lottery_ticket_spending": {2026: 100},
                "pool_betting_net_receipts": {2026: 1_000},
                "remote_gaming_net_losses": {2025: 1_000},
            },
        ),
        "bingo": ({"age": {2025: 30}}, {}, {"bingo_net_receipts": {2025: 1_000}}),
        "housing_benefit": (
            {"age": {2026: 32}, "employment_income": {2026: 10_000}},
            {
                "claims_universal_credit": {2026: False},
                "in_specified_or_temporary_accommodation": {2026: True},
                "benunit_rent": {2026: 10_400},
                "LHA_eligible": {2026: False},
            },
            {},
        ),
        "working_tax_credit": (
            {
                "age": {2026: 40},
                "employment_income": {2026: 4_000},
                "weekly_hours": {2026: 30},
            },
            {
                "claims_universal_credit": {2026: False},
                "in_specified_or_temporary_accommodation": {2026: True},
                "working_tax_credit": {2026: 2_000},
            },
            {},
        ),
        "tv_licence": (
            {"age": {2020: 80}},
            {"pension_credit": {2020: 0}},
            {},
        ),
        # A firm releasing spirits, cigarettes and vaping liquid at the excise
        # duty point, liable for each flat-rate gambling duty and bingo duty as
        # operator, sponsoring a skilled worker in 2025-26, when the skills
        # charge rose on 16 December, and importing cement under the carbon
        # border adjustment mechanism.
        "firm": (
            {
                "firm_alcohol_lpa_above_22": {2025: 100},
                "firm_cigarette_sticks": {2026: 1_000},
                "firm_cigarette_retail_value": {2026: 740},
                "firm_remote_betting_profits": {2026: 1_000},
                "firm_lottery_ticket_sales": {2026: 1_000},
                "firm_machine_games_standard_rate_net_takings": {2026: 1_000},
                "firm_machine_games_standard_rate_higher_stake_net_takings": {
                    2026: 500
                },
                "firm_pool_betting_profits": {2026: 1_000},
                "firm_remote_gaming_profits": {2025: 1_000},
                "firm_bingo_promotion_profits": {2025: 1_000},
                "firm_vaping_liquid_ml": {2026: 1_000},
                "firm_skills_charge_certificates": {2025: 1},
                "firm_cbam_emissions_cement": {2026: 2_750},
                "firm_cbam_goods_import_value": {2026: 100_000},
            },
            None,
            None,
        ),
    }
    case = request.param
    positive_first_segment = case.endswith("_positive_first_segment")
    case = case.removesuffix("_positive_first_segment")
    person, benunit, household = cases[case]
    if case == "working_tax_credit" and positive_first_segment:
        # With an early accommodation disregard, £3,500 qualifies for WTC
        # disregard in both segments but needs more than half the later rate.
        person = {**person, "employment_income": {2026: 3_500}}
    if case == "firm":
        situation = {"firms": {"firm": person}}
    else:
        situation = {
            "people": {"person": person},
            "benunits": {"benunit": {"members": ["person"], **benunit}},
            "households": {"household": {"members": ["person"], **household}},
        }
    scenarios = [None]
    if case == "tv_licence":
        # The claimant on Pension Credit also exercises the later discount.
        situation["people"]["claimant"] = {"age": {2020: 80}}
        situation["benunits"]["claimant"] = {
            "members": ["claimant"],
            "pension_credit": {2020: 1_000},
        }
        situation["households"]["claimant"] = {"members": ["claimant"]}
    parameter_changes = {}
    if case == "working_tax_credit":
        parameter_changes["gov.dwp.tax_credits.active"] = {"2026": True}
    if positive_first_segment:
        accommodation_rate = (
            "gov.dwp.housing_benefit.means_test.income_disregard."
            "specified_or_temporary_accommodation.single.older"
        )
        parameter_changes[accommodation_rate] = {"2026-04-06.2026-10-04": 50}
    if parameter_changes:
        scenarios = [Scenario(parameter_changes=parameter_changes)]
    if case == "bingo":
        # Exercise the later rate by halving the old rate on the abolition date.
        scenarios.append(
            Scenario(
                parameter_changes={
                    "gov.hmrc.gambling_duty.bingo.rate": {"2026-04-01.2026-04-05": 0.05}
                }
            )
        )
    return [
        (
            Simulation(situation=situation, scenario=scenario, trace=True),
            Simulation(situation=situation, scenario=scenario),
        )
        for scenario in scenarios
    ]


def _reference_name(node):
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return node.attr
    return None


def _aliases(tree):
    """Collect the possible targets of simple aliases within a file."""
    aliases = defaultdict(set)
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            for alias in node.names:
                if alias.asname:
                    aliases[alias.asname].add(alias.name)
        elif isinstance(node, ast.Assign) and (name := _reference_name(node.value)):
            for target in node.targets:
                if isinstance(target, ast.Name):
                    aliases[target.id].add(name)
    return aliases


def _called_names(tree, aliases):
    names = {
        name
        for node in ast.walk(tree)
        if isinstance(node, ast.Call) and (name := _reference_name(node.func))
    }
    while True:
        new_names = {
            target for name in names for target in aliases.get(name, ())
        } - names
        if not new_names:
            return names
        names.update(new_names)


def _segmented_variables(sources, variable_files):
    helper_calls = []
    file_calls = {}
    for path, source in sources:
        tree = ast.parse(source, filename=str(path))
        aliases = _aliases(tree)
        if path in variable_files:
            file_calls[path] = _called_names(tree, aliases)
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

    return {path.stem for path, calls in file_calls.items() if calls & entry_points}


def test_every_segmented_variable_is_listed():
    """List every variable file that calls a fiscal-year segmentation entry point."""
    root = Path(policyengine_uk.__file__).parent
    variable_files = set((root / "variables").rglob("*.py"))
    paths = variable_files.union((root / "utils").rglob("*.py"))
    sources = ((path, path.read_text()) for path in paths)
    assert _segmented_variables(sources, variable_files) == set(SEGMENTED_VARIABLES)


@pytest.mark.parametrize(
    "sources, expected",
    [
        pytest.param(
            {
                "by_name": (
                    "def formula():\n"
                    "    split = fiscal_year_segments\n"
                    "    return split(schedule, year)\n"
                )
            },
            {"by_name"},
            id="assignment",
        ),
        pytest.param(
            {
                "by_attribute": (
                    "split = excise.fiscal_year_segments\nsplit(schedule, year)\n"
                )
            },
            {"by_attribute"},
            id="attribute-assignment",
        ),
        pytest.param(
            {
                "by_chain": (
                    "from policyengine_uk.utils.excise import fiscal_year_segments as segment\n"
                    "split = segment\n"
                    "alias = split\n"
                    "alias(schedule, year)\n"
                )
            },
            {"by_chain"},
            id="alias-chain",
        ),
        pytest.param(
            {
                "helper_file": (
                    "def inner():\n"
                    "    return fiscal_year_segments(schedule, year)\n"
                    "def outer():\n"
                    "    return inner()\n"
                ),
                "uses_helper": (
                    "from .helper_file import outer\nsplit = outer\nsplit()\n"
                ),
            },
            {"helper_file", "uses_helper"},
            id="variable-file-helper",
        ),
        pytest.param(
            {
                "caller": "split = fiscal_year_segments\nsplit(schedule, year)\n",
                "string_only": 'example = "fiscal_year_segments(schedule, year)"\n',
                "comment_only": "# fiscal_year_segments(schedule, year)\n",
            },
            {"caller"},
            id="strings-and-comments",
        ),
    ],
)
def test_segmentation_scan(sources, expected):
    files = {
        Path("variables") / f"{name}.py": source for name, source in sources.items()
    }
    assert _segmented_variables(files.items(), files) == expected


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
    for traced, untraced in traced_and_untraced:
        reference = untraced.calculate(variable, year)
        assert (reference > 0).all()
        assert list(traced.calculate(variable, year)) == list(reference)


@pytest.mark.parametrize(
    "variable,traced_and_untraced,expected",
    [
        pytest.param(
            "housing_benefit_specified_or_temporary_accommodation_disregard",
            "housing_benefit_positive_first_segment",
            52 * (50 * 182 + 77.73 * 183) / 365,
            id="accommodation",
        ),
        pytest.param(
            "housing_benefit_wtc_disregard",
            "working_tax_credit_positive_first_segment",
            52 * 17.10,
            id="wtc",
        ),
    ],
    indirect=["traced_and_untraced"],
    scope="module",
)
def test_housing_benefit_parity_with_positive_first_segment(
    traced_and_untraced, variable, expected
):
    """Count both segments of the 5 October change for each claimant."""
    ((traced, untraced),) = traced_and_untraced
    reference = untraced.calculate(variable, 2026)
    assert list(reference) == pytest.approx([expected])
    assert list(traced.calculate(variable, 2026)) == list(reference)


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


def test_segments_read_through_a_traced_simulations_wrapper():
    """From policyengine-core 3.38 a traced simulation hands formulas its
    parameter tree wrapped, and each node or leaf read through it is
    wrapped too. The segments are the same as for the bare parameters,
    whether the wrapper holds the node or each leaf of a mapping. The
    machine games schedule in 2026-27 has two segments: the higher-stake
    switch turns on from 1 April 2027."""
    from policyengine_core.tracers import FullTracer
    from policyengine_core.tracers.tracing_parameter_node_at_instant import (
        TracingParameterNode,
    )

    machine_games = (
        CountryTaxBenefitSystem().parameters.gov.hmrc.gambling_duty.machine_games
    )
    schedule = {
        **machine_games.rates.children,
        "higher_stake_at_higher_rate": (
            machine_games.higher_stake_machines_at_higher_rate
        ),
    }
    tracer = FullTracer()

    def segments(node):
        return [(vars(r), share) for r, share in fiscal_year_segments(node, 2026)]

    expected = segments(schedule)
    assert len(expected) == 2
    wrapped_leaves = {
        name: TracingParameterNode(leaf, tracer, "default")
        for name, leaf in schedule.items()
    }
    assert segments(wrapped_leaves) == expected
    rates = machine_games.rates
    assert segments(TracingParameterNode(rates, tracer, "default")) == segments(rates)


@pytest.mark.parametrize(
    "variable, inputs",
    [
        ("beer_duty", {"beer_litres": 100}),
        (
            "machine_games_duty",
            {
                "machine_games_standard_rate_net_takings": 1_000,
                "machine_games_standard_rate_higher_stake_net_takings": 400,
            },
        ),
    ],
)
def test_a_traced_simulation_gives_the_same_duty(variable, inputs):
    """machine_games_duty passes a mapping that includes a separate leaf,
    beer_duty a node; both must work with tracing on, in the fiscal year
    2026-27, which the 1 April 2027 higher-stake change splits."""
    from policyengine_uk import Simulation

    situation = {
        "people": {"adult": {"age": {2026: 40}}},
        "benunits": {"benunit": {"members": ["adult"]}},
        "households": {
            "household": {
                "members": ["adult"],
                **{name: {2026: value} for name, value in inputs.items()},
            }
        },
    }
    plain = Simulation(situation=situation).calculate(variable, 2026)
    traced = Simulation(situation=situation, trace=True).calculate(variable, 2026)
    assert traced == pytest.approx(plain)
    assert plain[0] > 0
