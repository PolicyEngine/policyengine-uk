"""Article 6 scheduled basic rates from SI 2026/101, Schedule 1.

The table has native yearly rates for statutory groups 1–9 and native weekly
rates for groups 10–15. Article 42(5) of SI 2006/606 requires certified
assessments of 20% or more to be multiples of ten. These tests do not assess
medical eligibility, supplements, abatements, payment dates or cash receipts.
"""

from pathlib import Path

import numpy as np
import pytest
import yaml
from policyengine_core.parameters import ParameterNode

from policyengine_uk import CountryTaxBenefitSystem, Simulation
from policyengine_uk.model_api import STOCK, YEAR
from policyengine_uk.programs import budget_programs

PACKAGE = Path(__file__).parents[1]
PARAMETER_DIRECTORY = (
    PACKAGE / "parameters" / "gov" / "mod" / "war_pension_scheme" / "basic"
)
ROUTE = "war_disablement_pension_article6_route"
GROUP = "war_disablement_pension_assessed_rank_group"
ASSESSMENT = "war_disablement_pension_certified_disablement_percent"
STATUS = "war_disablement_pension_basic_rate_support_status"
WEEKLY_AVAILABLE = "war_disablement_pension_basic_weekly_rate_available"
YEARLY_AVAILABLE = "war_disablement_pension_basic_yearly_rate_available"
WEEKLY = "war_disablement_pension_basic_weekly_rate"
YEARLY = "war_disablement_pension_basic_yearly_rate"
CURRENCY_ATOL = 0.00005

# SI 2026/101, Schedule 1, PDF page 3: percent, weekly GBP, yearly GBP.
# Each column is transcribed independently; yearly amounts are not weekly × 52.
NATIVE_RATES = (
    (20, 49.62, 2_589),
    (30, 74.43, 3_884),
    (40, 99.24, 5_178),
    (50, 124.05, 6_473),
    (60, 148.86, 7_768),
    (70, 173.67, 9_062),
    (80, 198.48, 10_357),
    (90, 223.29, 11_651),
    (100, 248.10, 12_946),
)
BANDS = [row[0] for row in NATIVE_RATES]


def _situation(group=10, assessment=50, route=1):
    return {
        "people": {
            "person1": {
                "age": 70,
                "private_pension_income": {2026: 40_000},
                "afcs_reported": {2026: 2_600},
                "war_widows_pension_reported": {2026: 520},
                ROUTE: {2026: route},
                GROUP: {2026: group},
                ASSESSMENT: {2026: assessment},
            }
        },
        "benunits": {"benunit": {"members": ["person1"]}},
        "households": {"household": {"members": ["person1"]}},
    }


def _assert_status(simulation, name, period=2026):
    """The public UK calculate API decodes enum results to member names."""
    np.testing.assert_array_equal(simulation.calculate(STATUS, period), [name])


def _assert_money(actual, expected):
    np.testing.assert_allclose(actual, np.asarray(expected), atol=CURRENCY_ATOL, rtol=0)


def test_raw_parameters_preserve_the_legal_date_and_native_columns():
    """The 2026 Order commences on 6 April; neither column has an older oracle."""
    expected_lists = {
        "assessment_bands": BANDS,
        "weekly_rank_groups": [10, 11, 12, 13, 14, 15],
        "yearly_rank_groups": [1, 2, 3, 4, 5, 6, 7, 8, 9],
    }
    for name, expected in expected_lists.items():
        raw = yaml.safe_load((PARAMETER_DIRECTORY / f"{name}.yaml").read_text())
        values = {str(date): value for date, value in raw["values"].items()}
        assert values == {"2026-04-06": expected}

    for name, column, native_period in (
        ("weekly_rate", 1, "week"),
        ("yearly_rate", 2, "year"),
    ):
        raw = yaml.safe_load((PARAMETER_DIRECTORY / f"{name}.yaml").read_text())
        assert raw["metadata"]["type"] == "single_amount"
        assert raw["metadata"]["period"] == native_period
        assert raw["metadata"]["unit"] == "currency-GBP"
        assert len(raw["brackets"]) == len(NATIVE_RATES)
        for bracket, row in zip(raw["brackets"], NATIVE_RATES):
            thresholds = {
                str(date): value for date, value in bracket["threshold"].items()
            }
            amounts = {str(date): value for date, value in bracket["amount"].items()}
            assert thresholds == {"2026-04-06": row[0]}
            assert set(amounts) == {"2026-04-06"}
            _assert_money([amounts["2026-04-06"]], [row[column]])

    raw_node = ParameterNode("basic", directory_path=str(PARAMETER_DIRECTORY))
    for name, column in (("weekly_rate", 1), ("yearly_rate", 2)):
        scale = getattr(raw_node, name)("2026-04-06")
        _assert_money(
            scale.calc(np.asarray(BANDS)), [row[column] for row in NATIVE_RATES]
        )


def test_processed_2026_parameters_use_the_fiscal_snapshot():
    """The current UK converter selects 30 April for an ordinary fiscal leaf."""
    basic = (
        CountryTaxBenefitSystem()
        .parameters("2026-01-01")
        .gov.mod.war_pension_scheme.basic
    )
    np.testing.assert_array_equal(basic.assessment_bands, BANDS)
    np.testing.assert_array_equal(basic.weekly_rank_groups, [10, 11, 12, 13, 14, 15])
    np.testing.assert_array_equal(basic.yearly_rank_groups, [1, 2, 3, 4, 5, 6, 7, 8, 9])
    _assert_money(
        basic.weekly_rate.calc(np.asarray(BANDS)),
        [row[1] for row in NATIVE_RATES],
    )
    _assert_money(
        basic.yearly_rate.calc(np.asarray(BANDS)),
        [row[2] for row in NATIVE_RATES],
    )


@pytest.mark.parametrize(
    "group,variable,expected",
    [(10, WEEKLY, 248.10), (9, YEARLY, 12_946)],
)
def test_public_month_requests_retain_both_native_stock_units(
    group, variable, expected
):
    """A monthly request must not divide a native scheduled rate by twelve."""
    simulation = Simulation(situation=_situation(group=group, assessment=100))
    descriptor = simulation.tax_benefit_system.variables[variable]
    assert descriptor.definition_period == YEAR
    assert descriptor.quantity_type == STOCK
    _assert_money(simulation.calculate(variable, 2026), [expected])
    _assert_money(simulation.calculate(variable, "2026-07"), [expected])


def test_public_input_resets_recompute_the_rate_unit_and_status():
    """Public setters change the assessment, statutory group and route."""
    simulation = Simulation(situation=_situation(group=10, assessment=20))
    _assert_money(simulation.calculate(WEEKLY, 2026), [49.62])
    _assert_status(simulation, "SUPPORTED_WEEKLY")

    simulation.set_input(ASSESSMENT, 2026, np.array([100.0]))
    _assert_money(simulation.calculate(WEEKLY, 2026), [248.10])
    _assert_money(simulation.calculate(YEARLY, 2026), [0])

    simulation.set_input(GROUP, 2026, np.array([9.0]))
    _assert_status(simulation, "SUPPORTED_YEARLY")
    np.testing.assert_array_equal(simulation.calculate(WEEKLY_AVAILABLE, 2026), [False])
    np.testing.assert_array_equal(simulation.calculate(YEARLY_AVAILABLE, 2026), [True])
    _assert_money(simulation.calculate(WEEKLY, 2026), [0])
    _assert_money(simulation.calculate(YEARLY, 2026), [12_946])

    simulation.set_input(ROUTE, 2026, np.array([0.0]))
    _assert_status(simulation, "OUTSIDE_ARTICLE6")
    np.testing.assert_array_equal(simulation.calculate(WEEKLY_AVAILABLE, 2026), [False])
    np.testing.assert_array_equal(simulation.calculate(YEARLY_AVAILABLE, 2026), [False])
    _assert_money(simulation.calculate(WEEKLY, 2026), [0])
    _assert_money(simulation.calculate(YEARLY, 2026), [0])

    simulation.set_input(ROUTE, 2026, np.array([-1.0]))
    _assert_status(simulation, "UNKNOWN_ROUTE")
    simulation.set_input(ROUTE, 2026, np.array([1.0]))
    _assert_status(simulation, "SUPPORTED_YEARLY")
    _assert_money(simulation.calculate(YEARLY, 2026), [12_946])


def test_supported_year_does_not_leak_through_backdating_or_input_caches():
    """2025 and 2027 stay unsupported before and after a 2026 calculation."""
    situation = _situation(group=10, assessment=100)
    person = situation["people"]["person1"]
    for field, value in ((ROUTE, 1), (GROUP, 10), (ASSESSMENT, 100)):
        person[field] = {2025: value, 2026: value, 2027: value}
    simulation = Simulation(situation=situation)

    for year in (2025, 2026, 2027, 2025, 2026):
        if year == 2026:
            _assert_status(simulation, "SUPPORTED_WEEKLY", year)
            _assert_money(simulation.calculate(WEEKLY, year), [248.10])
        else:
            _assert_status(simulation, "UNSUPPORTED_YEAR", year)
            np.testing.assert_array_equal(
                simulation.calculate(WEEKLY_AVAILABLE, year), [False]
            )
            np.testing.assert_array_equal(
                simulation.calculate(YEARLY_AVAILABLE, year), [False]
            )
            _assert_money(simulation.calculate(WEEKLY, year), [0])
            _assert_money(simulation.calculate(YEARLY, year), [0])

    simulation.set_input(GROUP, 2027, np.array([9.0]))
    simulation.set_input(ASSESSMENT, 2027, np.array([20.0]))
    _assert_status(simulation, "UNSUPPORTED_YEAR", 2027)
    _assert_money(simulation.calculate(YEARLY, 2027), [0])
    _assert_status(simulation, "SUPPORTED_WEEKLY", 2026)
    _assert_money(simulation.calculate(WEEKLY, 2026), [248.10])


@pytest.mark.parametrize(
    "field,invalid_status",
    [
        (ROUTE, "INVALID_ROUTE"),
        (GROUP, "INVALID_RANK_GROUP"),
        (ASSESSMENT, "INVALID_ASSESSMENT"),
    ],
)
@pytest.mark.parametrize("value", [float("nan"), float("inf"), -float("inf")])
def test_nonfinite_facts_cannot_enable_a_rate(field, invalid_status, value):
    """The public input API may reject nonfinite facts before rate evaluation."""
    situation = _situation()
    situation["people"]["person1"][field] = {2026: value}
    try:
        simulation = Simulation(situation=situation)
    except ValueError as error:
        message = str(error).lower()
        assert field in message or "nan" in message or "inf" in message
        return
    _assert_status(simulation, invalid_status)
    np.testing.assert_array_equal(simulation.calculate(WEEKLY_AVAILABLE, 2026), [False])
    np.testing.assert_array_equal(simulation.calculate(YEARLY_AVAILABLE, 2026), [False])
    _assert_money(simulation.calculate(WEEKLY, 2026), [0])
    _assert_money(simulation.calculate(YEARLY, 2026), [0])


@pytest.mark.parametrize(
    "group,variable,expected", [(10, WEEKLY, 124.05), (9, YEARLY, 6_473)]
)
def test_scheduled_rate_facts_leave_existing_receipts_and_totals_unchanged(
    group, variable, expected
):
    """An optional pre-adjustment rate does not replace or add cash receipts."""
    with_facts = _situation(group=group, assessment=50)
    without_facts = _situation(group=group, assessment=50)
    for field in (ROUTE, GROUP, ASSESSMENT):
        without_facts["people"]["person1"].pop(field)
    baseline = Simulation(situation=without_facts)
    supported = Simulation(situation=with_facts)
    _assert_money(supported.calculate(variable, 2026), [expected])

    for name in (
        "afcs_reported",
        "afcs",
        "war_widows_pension_reported",
        "war_widows_pension",
        "household_benefits",
        "household_net_income",
        "hbai_household_net_income",
        "gov_spending",
        "gov_balance",
    ):
        np.testing.assert_array_equal(
            supported.calculate(name, 2026),
            baseline.calculate(name, 2026),
            err_msg=f"Scheduled basic-rate facts changed {name}",
        )


def test_war_disablement_basic_component_registry_metadata():
    """Run after core 2026 proof and the approved partial-component row."""
    registry = yaml.safe_load((PACKAGE / "programs.yaml").read_text())
    rows = [
        row
        for row in registry["programs"]
        if row["id"] == "war_disablement_pension_basic_rates"
    ]
    assert len(rows) == 1
    row = rows[0]
    for key, expected in {
        "category": "Other",
        "agency": "MOD",
        "status": "partial",
        "coverage": "UK",
        "variable": WEEKLY,
        "parameter_prefix": "gov.mod.war_pension_scheme.basic",
        "verified_start_year": 2026,
        "verified_end_year": 2026,
    }.items():
        assert row[key] == expected
    assert not {
        "budget",
        "group",
        "budget_dropped_when",
        "budget_uprating",
    }.intersection(row)
    assert {WEEKLY, YEARLY}.isdisjoint(term.variable for term in budget_programs())
