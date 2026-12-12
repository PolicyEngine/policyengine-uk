"""Public contracts for date-specific, noncash school-travel eligibility.

Education Act 1996 Schedule 35B and sections 8, 444(5), 512ZB and 579;
DfE May 2026 guidance pages 6, 11, 16–18 and 48. Expected legal values
come from those sources. Software support is explicitly limited to 2026.
"""

import ast
from datetime import date
from pathlib import Path

import numpy as np
import pytest
import yaml
from policyengine_core.errors import SituationParsingError

from policyengine_uk import CountryTaxBenefitSystem, Simulation
from policyengine_uk.model_api import STOCK, YEAR
from policyengine_uk.programs import budget_programs

PACKAGE = Path(__file__).parents[1]
PREFIX = "school_travel_"
ASSESSMENT = PREFIX + "assessment_date"
BIRTH = PREFIX + "verified_date_of_birth"
CSA = PREFIX + "compulsory_school_age"
COUNT = PREFIX + "nearer_suitable_school_count"
WALK = PREFIX + "walking_distance"
FINANCIAL = PREFIX + "financial_basis"
STATUS = PREFIX + "eligibility_status"
AVAILABLE = PREFIX + "eligibility_available"
ELIGIBLE = PREFIX + "statutory_eligible"
YES = "ELIGIBLE_IN_SUPPORTED_COMPONENT"
NO = "NOT_ELIGIBLE_IN_SUPPORTED_COMPONENT"

# Source: Schedule 35B insertion annotation: paragraphs 2–10,14,15 applied
# from 1 September 2007; the remaining routes applied from 1 September 2008.
# These dates describe this Schedule's application, not creation of section 444.
SOURCE_PARAMETERS = {
    "walking_distance_age_boundary": (8, "year", "2007-09-01"),
    "walking_distance_under_age_boundary": (2, "mile", "2007-09-01"),
    "walking_distance_at_or_above_age_boundary": (3, "mile", "2007-09-01"),
    "extended_rights_secondary_age": (11, "year", "2007-09-01"),
    "extended_rights_minimum_walking_distance": (2, "mile", "2007-09-01"),
    "secondary_maximum_road_distance": (6, "mile", "2008-09-01"),
    "religion_or_belief_maximum_road_distance": (15, "mile", "2008-09-01"),
    "secondary_nearer_school_count_limit": (3, "school", "2008-09-01"),
}

INPUT_DEFAULTS = {
    ASSESSMENT: "0001-01-01",
    BIRTH: "0001-01-01",
    PREFIX + "assessment_territory": "UNKNOWN",
    PREFIX + "assessment_context": "UNKNOWN",
    CSA: "UNKNOWN",
    PREFIX + "qualifying_school": "UNKNOWN",
    PREFIX + "nearer_school_arrangements": "UNKNOWN",
    PREFIX + "suitable_boarding_arrangements": "UNKNOWN",
    WALK: -1,
    PREFIX + "road_distance": -1,
    COUNT: -1,
    PREFIX + "mobility_assessment": "UNKNOWN",
    PREFIX + "route_safety": "UNKNOWN",
    FINANCIAL: "UNKNOWN",
    PREFIX + "religion_or_belief_preference": "UNKNOWN",
    PREFIX + "nearer_suitable_belief_school": "UNKNOWN",
}


def _facts():
    return {
        ASSESSMENT: "2026-06-15",
        BIRTH: "2014-01-15",
        PREFIX + "assessment_territory": "ENGLAND",
        PREFIX + "assessment_context": "REGISTERED_SINGLE_NEW_ASSESSMENT",
        CSA: "YES",
        PREFIX + "qualifying_school": "YES",
        PREFIX + "nearer_school_arrangements": "YES",
        PREFIX + "suitable_boarding_arrangements": "NO",
        WALK: 2.5,
        PREFIX + "road_distance": 5,
        COUNT: 2,
        PREFIX + "mobility_assessment": "ABLE_TO_WALK",
        PREFIX + "route_safety": "SAFE_ACCOMPANIED_ROUTE",
        FINANCIAL: "TARGETED_FSM_512ZB4",
        PREFIX + "religion_or_belief_preference": "NO",
        PREFIX + "nearer_suitable_belief_school": "NO",
    }


def _situation(facts=None, legacy_age=12):
    child = {"age": {2026: legacy_age}}
    child.update({k: {2026: v} for k, v in (facts or _facts()).items()})
    return {
        "people": {"person1": child},
        "benunits": {"benunit": {"members": ["person1"]}},
        "households": {"household": {"members": ["person1"]}},
    }


def _assert_status(simulation, expected, period=2026):
    np.testing.assert_array_equal(simulation.calculate(STATUS, period), [expected])
    np.testing.assert_array_equal(
        simulation.calculate(AVAILABLE, period), [expected in (YES, NO)]
    )
    np.testing.assert_array_equal(
        simulation.calculate(ELIGIBLE, period), [expected == YES]
    )


def _registered_system():
    system = CountryTaxBenefitSystem()
    # Fail RED for the actual missing new variable before testing its contracts.
    assert STATUS in system.variables, f"Missing new variable: {STATUS}"
    return system


def test_source_parameters_retain_native_values_units_and_schedule_dates():
    system = _registered_system()
    directory = PACKAGE / "parameters/gov/dfe/school_travel"
    processed = system.parameters("2026-01-01").gov.dfe.school_travel
    for name, (expected, unit, first_date) in SOURCE_PARAMETERS.items():
        raw = yaml.safe_load((directory / f"{name}.yaml").read_text())
        values = {str(key): value for key, value in raw["values"].items()}
        assert min(values) == first_date
        assert values[first_date] == expected
        assert raw["metadata"]["unit"] == unit
        assert getattr(processed, name) == expected


def test_public_month_requests_preserve_native_stock_values_and_types():
    simulation = Simulation(situation=_situation())
    _assert_status(simulation, YES)
    for name in [*INPUT_DEFAULTS, STATUS, AVAILABLE, ELIGIBLE]:
        variable = simulation.tax_benefit_system.variables[name]
        assert variable.entity.key == "person"
        assert variable.definition_period == YEAR
        assert variable.quantity_type == STOCK
    for method in (simulation.calculate, simulation.calculate_output):
        for name, expected in (
            (STATUS, YES),
            (AVAILABLE, True),
            (ELIGIBLE, True),
            (COUNT, 2),
            (WALK, 2.5),
            (FINANCIAL, "TARGETED_FSM_512ZB4"),
        ):
            np.testing.assert_array_equal(method(name, "2026-07"), [expected])
        for name, expected in ((ASSESSMENT, "2026-06-15"), (BIRTH, "2014-01-15")):
            np.testing.assert_array_equal(
                method(name, "2026-07"), np.array([expected], dtype="datetime64[D]")
            )
        assert method(ASSESSMENT, "2026-07").dtype == np.dtype("datetime64[D]")


def test_public_setters_recompute_birthdays_counts_and_certified_facts():
    facts = _facts()
    facts.update(
        {
            BIRTH: "2018-06-16",
            WALK: 2.5,
            PREFIX + "nearer_school_arrangements": "NO",
            FINANCIAL: "NEITHER_TARGETED_FSM_NOR_CURRENT_MAX_WTC",
        }
    )
    simulation = Simulation(situation=_situation(facts, legacy_age=8))
    _assert_status(simulation, YES)  # Seven on 15 June; annual age at October is eight.
    simulation.set_input(BIRTH, 2026, np.array(["2018-06-15"], dtype="datetime64[D]"))
    _assert_status(simulation, NO)  # Correcting the certified birthday reaches eight.
    simulation.set_input(BIRTH, 2026, np.array(["2018-06-16"], dtype="datetime64[D]"))
    _assert_status(simulation, YES)
    simulation.set_input(
        ASSESSMENT, 2026, np.array(["2026-06-16"], dtype="datetime64[D]")
    )
    _assert_status(simulation, NO)  # Eight: within three miles, no other route.
    financial = simulation.tax_benefit_system.variables[FINANCIAL].possible_values
    simulation.set_input(FINANCIAL, 2026, np.array([financial.TARGETED_FSM_512ZB4]))
    _assert_status(simulation, YES)  # Primary extended route starts at eight.
    csa = simulation.tax_benefit_system.variables[CSA].possible_values
    simulation.set_input(CSA, 2026, np.array([csa.NO]))
    _assert_status(simulation, NO)
    simulation.set_input(CSA, 2026, np.array([csa.YES]))
    _assert_status(simulation, YES)

    simulation = Simulation(situation=_situation())  # A separate twelve-year-old.
    _assert_status(simulation, YES)
    simulation.set_input(COUNT, 2026, np.array([3.0]))
    _assert_status(simulation, NO)  # Twelve, third-nearest route is unavailable.
    simulation.set_input(COUNT, 2026, np.array([2.0]))
    _assert_status(simulation, YES)


def test_unsupplied_year_resets_dates_numeric_facts_and_enum_certificates():
    simulation = Simulation(situation=_situation())
    _assert_status(simulation, YES)
    for name, expected in INPUT_DEFAULTS.items():
        actual = simulation.calculate(name, 2027)
        if name in (ASSESSMENT, BIRTH):
            np.testing.assert_array_equal(
                actual, np.array([expected], dtype="datetime64[D]")
            )
        else:
            np.testing.assert_array_equal(actual, [expected])
    _assert_status(simulation, "UNSUPPORTED_DATE", 2027)
    _assert_status(simulation, YES, 2026)


@pytest.mark.parametrize("field", [ASSESSMENT, BIRTH])
@pytest.mark.parametrize("bad_date", ["2026-02-30", "not-a-date", "2026-2-3"])
def test_malformed_dates_are_builder_errors_not_negative_eligibility(field, bad_date):
    system = _registered_system()
    assert field in system.variables, f"Missing new date input: {field}"
    facts = _facts()
    facts[field] = bad_date
    with pytest.raises(SituationParsingError) as error:
        Simulation(situation=_situation(facts))
    assert field in str(error.value)


@pytest.mark.parametrize("field", [WALK, PREFIX + "road_distance", COUNT])
@pytest.mark.parametrize("value", [float("nan"), -float("inf")])
def test_nonfinite_relevant_facts_are_invalid_or_rejected_at_input(field, value):
    system = _registered_system()
    facts = _facts()
    facts[field] = value
    try:
        simulation = Simulation(situation=_situation(facts))
    except (SituationParsingError, ValueError) as error:
        assert (
            field in str(error)
            or "nan" in str(error).lower()
            or "inf" in str(error).lower()
        )
        return
    _assert_status(simulation, "INVALID_FACTS")


def test_component_has_no_cash_proxy_dependencies():
    _registered_system()
    directory = PACKAGE / "variables/gov/dfe/school_travel"
    paths = list(directory.glob("*.py")) + [PACKAGE / "utils/school_travel.py"]
    assert paths and all(path.exists() for path in paths)
    called_strings = set()
    for path in paths:
        tree = ast.parse(path.read_text())
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                called_strings.update(
                    value.value
                    for value in node.args
                    if isinstance(value, ast.Constant) and isinstance(value.value, str)
                )
    assert {"free_school_meals", "working_tax_credit", "travel_grant"}.isdisjoint(
        called_strings
    )


def test_nonmonetary_eligibility_leaves_existing_receipts_and_budgets_unchanged():
    _registered_system()
    child = {"age": {2026: 12}}
    parent = {"age": {2026: 40}, "employment_income": {2026: 40_000}}
    base = {
        "people": {"person1": parent, "person2": child},
        "benunits": {"benunit": {"members": ["person1", "person2"]}},
        "households": {"household": {"members": ["person1", "person2"]}},
    }
    supported = {
        **base,
        "people": {
            "person1": dict(parent),
            "person2": {
                **child,
                **{name: {2026: value} for name, value in _facts().items()},
            },
        },
    }
    baseline_simulation = Simulation(situation=base)
    supported_simulation = Simulation(situation=supported)
    np.testing.assert_array_equal(
        supported_simulation.calculate(ELIGIBLE, 2026), [False, True]
    )
    for name in (
        "free_school_meals",
        "working_tax_credit",
        "travel_grant",
        "household_benefits",
        "household_net_income",
        "hbai_household_net_income",
        "gov_spending",
        "gov_balance",
    ):
        np.testing.assert_array_equal(
            supported_simulation.calculate(name, 2026),
            baseline_simulation.calculate(name, 2026),
            err_msg=f"Noncash eligibility changed {name}",
        )


def test_partial_registry_is_nonmonetary_and_excluded_from_budget_terms():
    _registered_system()
    registry = yaml.safe_load((PACKAGE / "programs.yaml").read_text())
    rows = [
        row for row in registry["programs"] if row["id"] == "school_travel_eligibility"
    ]
    assert len(rows) == 1
    row = rows[0]
    for key, expected in {
        "category": "Other",
        "agency": "DfE",
        "status": "partial",
        "coverage": "England",
        "variable": STATUS,
        "parameter_prefix": "gov.dfe.school_travel",
        "verified_start_year": 2026,
        "verified_end_year": 2026,
    }.items():
        assert row[key] == expected
    assert not {
        "budget",
        "group",
        "budget_uprating",
        "budget_dropped_when",
    }.intersection(row)
    assert {STATUS, AVAILABLE, ELIGIBLE}.isdisjoint(
        term.variable for term in budget_programs()
    )
