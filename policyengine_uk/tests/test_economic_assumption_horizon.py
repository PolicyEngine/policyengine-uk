"""The economic assumption indices run as far as the growth series behind them.

Every index under ``gov.economic_assumptions.indices`` used to stop at 2039,
while the year-on-year growth series run to the 2070s. A parameter carries its
final value forward rather than raising, so everything uprated by an index,
the State Pension included, froze at its 2039 level with no error.

Invariants:

1. Horizon: non-pension growth series set the common end year. The private
   pension index alone can continue to its last lagged RPI observation.
   The indices read each series on 1 January, so a value dated
   later in a year counts from the next year.
2. Compounding: each index is 1 in its first year and, for every later year to
   the horizon, the previous year's value times one plus that year's growth,
   rounded to 5 decimal places (the earnings and triple lock indices keep their
   full precision). The five in ``INDEX_BASES`` start from a fixed level
   in a later year and work backwards without rounding for earlier years
   (``test_cpi_rpi_outturn.py``).
   A series that ends sooner holds its final growth rate.
3. Uprating: every parameter uprated by an index that still moves after 2039
   moves with it, unless its value is zero.
4. Reforms: the horizon follows a reformed series. A dated change inside the
   horizon leaves the common horizon where it is, though after a change of RPI
   the private pension index can end a year later. A dated change past it
   extends it. An undated change states the series to 2100, and every index
   follows it there. A change of private pension growth moves only that index.
"""

from pathlib import Path

import pytest
import yaml
from hypothesis import given, settings
from hypothesis import strategies as st
from policyengine_core.parameters import Parameter, ParameterNode, get_parameter

from policyengine_uk import Simulation, system
from policyengine_uk.model_api import Scenario
from policyengine_uk.parameters.gov.economic_assumptions.create_economic_assumption_indices import (
    UNROUNDED_INDICES,
    create_economic_assumption_indices,
    growth_horizon,
    last_year,
)

ECONOMIC_ASSUMPTIONS = system.parameters.gov.economic_assumptions
HORIZON = growth_horizon(ECONOMIC_ASSUMPTIONS.yoy_growth)
YOY_GROWTH_FILE = (
    Path(__file__).parents[1]
    / "parameters"
    / "gov"
    / "economic_assumptions"
    / "yoy_growth.yaml"
)
# The year the indices stopped at before they followed the growth series.
OLD_LAST_INDEX_YEAR = 2039
CPI_GROWTH = "gov.economic_assumptions.yoy_growth.obr.consumer_price_index"
RPI_GROWTH = "gov.economic_assumptions.yoy_growth.obr.rpi"


def _parameters(node: ParameterNode) -> list:
    return [p for p in node.get_descendants() if isinstance(p, Parameter)]


def _years_in_growth_file() -> dict:
    """First and last year of each series in yoy_growth.yaml, read from the file."""
    years = {}

    def visit(node, path):
        if "values" in node:
            dated = [int(str(key)[:4]) for key in node["values"]]
            years[path] = (min(dated), max(dated))
        for key, child in node.items():
            if key not in ("values", "metadata", "description"):
                visit(child, f"{path}.{key}")

    visit(yaml.safe_load(YOY_GROWTH_FILE.read_text()), "yoy_growth")
    return years


def test_the_horizon_is_a_year_past_the_growth_file():
    """The lagged series run one year past the last year in the file."""
    last_in_file = max(last for _, last in _years_in_growth_file().values())

    assert HORIZON == last_in_file + 1
    lagged_cpi = ECONOMIC_ASSUMPTIONS.yoy_growth.obr.lagged_cpi
    assert last_year(lagged_cpi) == HORIZON


def test_every_index_ends_where_the_growth_series_end():
    indices = _parameters(ECONOMIC_ASSUMPTIONS.indices)
    names = {index.name for index in indices}

    for growth in _parameters(ECONOMIC_ASSUMPTIONS.yoy_growth):
        assert growth.name.replace("yoy_growth", "indices") in names
    # The Universal Credit rebalancing indices have no growth series of their
    # own, and follow the benefit index to the same year.
    for index in indices:
        assert last_year(index) == HORIZON, index.name


def test_every_index_compounds_its_growth_through_the_horizon():
    """Checked from 2030, after every series has started.

    Backdating fills each processed series and index back to 2015 with its
    first value, so the recursion only holds from the year a series starts.
    ``test_only_private_pensions_can_outlast_the_common_horizon`` checks it from the
    start year on generated series.
    """
    first_checked = 2030
    assert all(first < first_checked for first, _ in _years_in_growth_file().values())
    for growth in _parameters(ECONOMIC_ASSUMPTIONS.yoy_growth):
        index = get_parameter(
            system.parameters, growth.name.replace("yoy_growth", "indices")
        )
        for year in range(first_checked, HORIZON + 1):
            expected = index(str(year - 1)) * (1 + growth(str(year)))
            if growth.name not in UNROUNDED_INDICES:
                expected = round(expected, 5)
            assert index(str(year)) == pytest.approx(expected, rel=1e-12), (
                index.name,
                year,
            )
        # Past the horizon an index holds its last value.
        assert index(str(HORIZON + 10)) == index(str(HORIZON)), index.name


def test_the_state_pension_keeps_rising_after_2039():
    """Both State Pension rates move with the triple lock index to the horizon.

    Each April's rate is the year before's raised by the index's growth and
    rounded to the nearest 5p (``create_rate_projection``), so it lands within
    2.5p of the unrounded product.
    """
    triple_lock = ECONOMIC_ASSUMPTIONS.indices.triple_lock
    state_pension = system.parameters.gov.dwp.state_pension

    for amount in (
        state_pension.new_state_pension.amount,
        state_pension.basic_state_pension.amount,
    ):
        for year in range(OLD_LAST_INDEX_YEAR + 1, HORIZON + 1):
            assert amount(str(year)) > amount(str(year - 1)), (amount.name, year)
            unrounded = amount(str(year - 1)) * (
                triple_lock(str(year)) / triple_lock(str(year - 1))
            )
            assert abs(amount(str(year)) - unrounded) <= 0.025 + 1e-9, (
                amount.name,
                year,
            )
        assert last_year(amount) == HORIZON, amount.name


def test_no_uprated_parameter_freezes_after_2039():
    """A parameter uprated by a series that moves after 2039 moves too."""
    checked = 0
    for parameter in _parameters(system.parameters.gov):
        uprating = (parameter.metadata or {}).get("uprating")
        if uprating is None:
            continue
        uprater_name = uprating if isinstance(uprating, str) else uprating["parameter"]
        if uprater_name == "self":
            continue
        uprater = get_parameter(system.parameters, uprater_name)
        before = parameter(str(OLD_LAST_INDEX_YEAR))
        if not isinstance(before, (int, float)) or before == 0:
            continue
        if uprater(str(OLD_LAST_INDEX_YEAR)) == uprater(str(HORIZON)):
            continue
        checked += 1
        assert parameter(str(HORIZON)) != before, parameter.name

    # The State Pension, benefit rates and tax thresholds are all in here.
    assert checked > 100


growth_rates = st.floats(min_value=-0.1, max_value=0.2, allow_nan=False)


@st.composite
def growth_trees(draw):
    """A yoy_growth node of Jan-1-dated series, some nested, of mixed lengths."""
    series, nested = {}, {}
    for number in range(draw(st.integers(min_value=1, max_value=5))):
        start = draw(st.integers(min_value=2000, max_value=2030))
        length = draw(st.integers(min_value=1, max_value=60))
        values = {
            f"{year}-01-01": draw(growth_rates) for year in range(start, start + length)
        }
        node = nested if draw(st.booleans()) else series
        node[f"series_{number}"] = {"values": values}
    if nested:
        series["nested"] = nested
    # Start after the fixed 2022 base so the same compounding check applies.
    pension_end = draw(st.integers(min_value=2023, max_value=2090))
    series["obr"] = {
        "private_pension_index": {
            "values": {"2023-01-01": 0.02, f"{pension_end}-01-01": 0.03}
        }
    }
    return ParameterNode(
        "",
        data={"gov": {"economic_assumptions": {"yoy_growth": series}}},
    )


@settings(max_examples=200, deadline=None)
@given(tree=growth_trees())
def test_only_private_pensions_can_outlast_the_common_horizon(tree):
    growth = tree.gov.economic_assumptions.yoy_growth
    pension = growth.obr.private_pension_index
    common = max(last_year(s) for s in _parameters(growth) if s is not pension)

    create_economic_assumption_indices(tree)

    for series in _parameters(growth):
        horizon = max(common, last_year(pension)) if series is pension else common
        index = get_parameter(tree, series.name.replace("yoy_growth", "indices"))
        start = int(series.values_list[-1].instant_str[:4])

        assert last_year(index) == horizon
        assert index(str(start)) == 1.0
        for year in range(start + 1, horizon + 1):
            # Past its last year a series holds its final growth rate.
            expected = round(index(str(year - 1)) * (1 + series(str(year))), 5)
            assert index(str(year)) == expected


def test_a_growth_value_dated_after_1_january_reaches_the_index():
    tree = ParameterNode(
        "",
        data={
            "gov": {
                "economic_assumptions": {
                    "yoy_growth": {
                        "series": {"values": {"2030-01-01": 0.1, "2030-06-01": 0.2}}
                    }
                }
            }
        },
    )

    create_economic_assumption_indices(tree)

    index = tree.gov.economic_assumptions.indices.series
    assert last_year(index) == 2031
    assert index("2030") == 1.0
    assert index("2031") == 1.2


def test_an_empty_growth_node_builds_no_indices():
    tree = ParameterNode(
        "",
        data={"gov": {"economic_assumptions": {"yoy_growth": {"metadata": {}}}}},
    )

    create_economic_assumption_indices(tree)

    assert _parameters(tree.gov.economic_assumptions.indices) == []


def reformed_system(growth, series=CPI_GROWTH):
    situation = {
        "people": {"person": {"age": {2030: 70}}},
        "benunits": {"benunit": {"members": ["person"]}},
        "households": {"household": {"members": ["person"]}},
    }
    scenario = Scenario(parameter_changes={series: growth})
    return Simulation(situation=situation, scenario=scenario).tax_benefit_system


def test_a_dated_growth_reform_keeps_the_horizon():
    assumptions = reformed_system({"2030": 0.03}).parameters.gov.economic_assumptions

    assert growth_horizon(assumptions.yoy_growth) == HORIZON
    assert last_year(assumptions.indices.obr.rpi) == HORIZON


def test_a_dated_growth_reform_past_the_data_extends_the_index():
    """A change ending on 31 March 2080 restores the old rate on 1 April.

    The builder sees that April value, so the index runs to January 2081.
    Fiscal conversion then moves the RPI series to January 2080. Private
    pensions rise by the RPI of the year before, so their growth series has a
    value for one more year, and the horizon read from all the series is 2081.
    """
    reformed = reformed_system({"2080-01-01.2080-03-31": 0.05}, series=RPI_GROWTH)
    assumptions = reformed.parameters.gov.economic_assumptions
    index = assumptions.indices.obr.rpi
    held_rate = ECONOMIC_ASSUMPTIONS.yoy_growth.obr.rpi(str(HORIZON))

    assert last_year(index) == 2081
    assert growth_horizon(assumptions.yoy_growth) == 2081
    assert index("2080") == round(index("2079") * 1.05, 5)
    assert index("2081") == round(index("2080") * (1 + held_rate), 5)


def test_an_undated_growth_reform_extends_the_horizon_past_the_data():
    """Intended: an undated change states the series out to 2100.

    Every index follows it there, so the years the data covers do not depend
    on where the reform's own series stops.
    """
    assumptions = reformed_system(0.03).parameters.gov.economic_assumptions
    horizon = growth_horizon(assumptions.yoy_growth)

    assert horizon > HORIZON
    assert last_year(assumptions.indices.obr.rpi) == horizon
    rpi = ECONOMIC_ASSUMPTIONS.indices.obr.rpi
    assert assumptions.indices.obr.rpi(str(HORIZON)) == rpi(str(HORIZON))
