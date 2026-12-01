import numpy as np
import pytest
from policyengine_core.errors import SituationParsingError

from policyengine_uk import Simulation


@pytest.mark.parametrize(
    "explicit", [(), ("households",), ("benunits",), ("households", "benunits")]
)
def test_each_omitted_group_section_puts_all_people_in_one_group(explicit):
    situation = {
        "people": {
            "a": {"employment_income": {2026: 100}},
            "b": {"employment_income": {2026: 200}},
        },
    }
    for plural in explicit:
        situation[plural] = {"first": {"members": "a"}, "second": {"members": ["b"]}}

    simulation = Simulation(situation=situation)

    for plural, entity in (("households", "household"), ("benunits", "benunit")):
        expected = [100, 200] if plural in explicit else [300]
        np.testing.assert_array_equal(
            simulation.calculate("employment_income", 2026, map_to=entity), expected
        )


@pytest.mark.parametrize(
    "plural,entity,variable",
    [
        ("households", "household", "rent"),
        ("benunits", "benunit", "baseline_child_benefit_entitlement"),
    ],
)
@pytest.mark.parametrize("explicit_count", [1, 2])
def test_an_unlisted_person_gets_a_group_with_default_inputs(
    plural, entity, variable, explicit_count
):
    people = {"a": {}, "b": {}, "c": {}}
    groups = {
        f"group_{person}": {"members": [person], variable: {2026: number * 900}}
        for number, person in enumerate(people, 1)
        if number <= explicit_count
    }
    situation = {"people": people, plural: groups}

    simulation = Simulation(situation=situation)

    np.testing.assert_array_equal(
        simulation.populations[entity].members_entity_id, [0, 1, 2]
    )
    np.testing.assert_array_equal(
        simulation.calculate(variable, 2026),
        [900, 0, 0] if explicit_count == 1 else [900, 1800, 0],
    )
    assert len(situation[plural]) == explicit_count


def test_generated_groups_follow_people_order_and_have_unique_ids():
    simulation = Simulation(
        situation={
            "people": {"a": {}, "z": {}, "b": {}, "b_1": {}},
            "households": {"b": {"members": ["a"], "rent": {2026: 900}}},
        }
    )

    households = simulation.populations["household"]
    assert len(set(households.ids)) == 4
    assert list(households.ids[:2]) == ["b", "z"]
    assert households.ids[-1] == "b_1"
    np.testing.assert_array_equal(households.members_entity_id, [0, 1, 2, 3])
    np.testing.assert_array_equal(simulation.calculate("rent", 2026), [900, 0, 0, 0])


def test_an_empty_group_section_gives_each_person_a_group():
    simulation = Simulation(situation={"people": {"b": {}, "a": {}}, "benunits": {}})

    assert list(simulation.populations["benunit"].ids) == ["b", "a"]
    np.testing.assert_array_equal(
        simulation.populations["benunit"].members_entity_id, [0, 1]
    )
    assert simulation.populations["household"].count == 1


def test_generated_groups_keep_default_inputs_when_axes_expand_the_population():
    simulation = Simulation(
        situation={
            "people": {"a": {}, "b": {}},
            "households": {"home": {"members": ["a"], "rent": {2026: 900}}},
            "axes": [
                [{"name": "age", "min": 20, "max": 21, "count": 2, "period": "2026"}]
            ],
        }
    )

    assert simulation.populations["household"].ids == ["home0", "b0", "home1", "b1"]
    np.testing.assert_array_equal(simulation.calculate("age", 2026), [20, 40, 21, 40])
    np.testing.assert_array_equal(simulation.calculate("rent", 2026), [900, 0, 900, 0])


@pytest.mark.parametrize("entity", ["household", "benunit", "person"])
def test_axes_keep_ids_unique_across_cells(entity):
    situation = {
        "people": {"a": {}, "b": {}},
        "households": {"b1": {"members": ["a"], "rent": {2026: 900}}},
        "axes": [
            [{"name": "age", "min": 20, "max": 30, "count": 11, "period": "2026"}]
        ],
    }
    if entity == "benunit":
        situation["benunits"] = {"b1": {"members": ["a"]}}
    elif entity == "person":
        situation["people"] = {"b1": {}, "b": {}}
        situation["households"]["b1"]["members"] = ["b1"]
    simulation = Simulation(situation=situation)

    ids = simulation.populations[entity].ids
    assert len(ids) == len(set(ids)) == 22
    np.testing.assert_array_equal(simulation.calculate("rent", 2026), [900, 0] * 11)


@pytest.mark.parametrize(
    "variable,period,suggestion",
    [
        ("employment_income", "2026-03", "Use a year, such as 2026."),
        ("electricity_consumption_kwh", "2026-03-15", "Use a month, such as 2026-03."),
        ("employment_income", "ETERNITY", "Use a year instead of ETERNITY."),
    ],
)
def test_axes_reject_periods_incompatible_with_the_variable(
    variable, period, suggestion
):
    with pytest.raises(SituationParsingError) as error:
        Simulation(
            situation={
                "people": {"a": {}},
                "axes": [
                    [
                        {
                            "name": variable,
                            "min": 600,
                            "max": 1200,
                            "count": 2,
                            "period": period,
                        }
                    ]
                ],
            }
        )

    assert suggestion in error.value.error["axes"][0][0]["period"]


def test_singular_entity_shortcuts_can_be_combined_with_plural_sections():
    simulation = Simulation(
        situation={
            "person": {"age": 30},
            "benunits": {"unit": {"members": "person"}},
            "household": {"members": "person", "rent": 900},
        }
    )

    np.testing.assert_array_equal(simulation.calculate("age", 2025), [30])
    np.testing.assert_array_equal(simulation.calculate("rent", 2025), [900])


@pytest.mark.parametrize(
    "extra,invalid_section",
    [
        ({"benunitz": {}}, "benunitz"),
        ({"households": {"home": {"members": ["a"]}}}, "households"),
    ],
)
def test_singular_entity_shortcuts_reject_unknown_or_duplicate_sections(
    extra, invalid_section
):
    with pytest.raises(SituationParsingError) as error:
        Simulation(
            situation={"people": {"a": {}}, "household": {"members": ["a"]}, **extra}
        )

    assert invalid_section in error.value.error


@pytest.mark.parametrize("period", ["2026-01", "2026-03"])
def test_an_annual_input_rejects_month_keys_with_a_suggested_year(period):
    with pytest.raises(SituationParsingError) as error:
        Simulation(situation={"people": {"a": {"employment_income": {period: 600}}}})

    message = error.value.error["people"]["a"]["employment_income"][period]
    assert "year" in message
    assert "2026" in message


@pytest.mark.parametrize(
    "situation,path",
    [
        ({"people": {"a": {"age": {"ETERNITY": 30}}}}, ("people", "a", "age")),
        (
            {
                "people": {"a": {}},
                "benunits": {
                    "family": {"members": ["a"], "universal_credit": {"ETERNITY": 600}}
                },
            },
            ("benunits", "family", "universal_credit"),
        ),
    ],
)
def test_a_yearly_variable_rejects_eternity_at_the_input_path(situation, path):
    with pytest.raises(SituationParsingError) as error:
        Simulation(situation=situation)

    messages = error.value.error
    for key in path:
        messages = messages[key]
    assert "ETERNITY" in messages["ETERNITY"]
    assert "year" in messages["ETERNITY"]


def test_no_uk_variable_has_an_eternity_definition():
    simulation = Simulation(situation={"people": {"a": {}}})

    assert not any(
        variable.definition_period == "eternity"
        for variable in simulation.tax_benefit_system.variables.values()
    )


@pytest.mark.parametrize(
    "method,variable,expected",
    [
        ("calculate", "electricity_consumption_kwh", 1200),
        ("calculate_add", "electricity_consumption_kwh", 1200),
        ("calculate_divide", "rent", 900),
    ],
)
def test_calculation_methods_default_to_2025(method, variable, expected):
    simulation = Simulation(
        situation={
            "people": {"a": {}},
            "households": {
                "home": {
                    "members": ["a"],
                    "electricity_consumption_kwh": {2025: 1200, 2026: 2400},
                    "rent": {2025: 900, 2026: 1800},
                },
            },
        }
    )

    np.testing.assert_array_equal(getattr(simulation, method)(variable), [expected])
    simulation.default_calculation_period = 2026
    np.testing.assert_array_equal(getattr(simulation, method)(variable), [2 * expected])


@pytest.fixture
def electricity_situation():
    return {
        "people": {"a": {}},
        "households": {"home": {"members": ["a"]}},
    }


@pytest.mark.parametrize(
    "inputs", [{2026: 1200, "2026-01": 210}, {"2026-01": 210, 2026: 1200}]
)
def test_a_monthly_input_gets_its_own_share_of_the_annual_total(
    electricity_situation, inputs
):
    electricity_situation["households"]["home"]["electricity_consumption_kwh"] = inputs
    simulation = Simulation(situation=electricity_situation)

    np.testing.assert_array_equal(
        simulation.calculate("electricity_consumption_kwh", "2026-01"), [210]
    )
    np.testing.assert_array_equal(
        simulation.calculate("electricity_consumption_kwh", "2026-02"), [90]
    )
    np.testing.assert_array_equal(
        simulation.calculate("electricity_consumption_kwh", "2026-12"), [90]
    )
    np.testing.assert_array_equal(
        simulation.calculate_add("electricity_consumption_kwh", 2026), [1200]
    )
    np.testing.assert_array_equal(
        simulation.calculate("electricity_consumption_kwh", 2026), [1200]
    )


def test_an_annual_input_for_a_monthly_flow_spreads_evenly(electricity_situation):
    electricity_situation["households"]["home"]["electricity_consumption_kwh"] = {
        2026: 1200
    }
    simulation = Simulation(situation=electricity_situation)

    for month in range(1, 13):
        np.testing.assert_array_equal(
            simulation.calculate("electricity_consumption_kwh", f"2026-{month:02}"),
            [100],
        )
    np.testing.assert_array_equal(
        simulation.calculate("electricity_consumption_kwh", 2026), [1200]
    )


def test_a_monthly_input_carries_forward_from_its_first_month(electricity_situation):
    electricity_situation["households"]["home"]["electricity_consumption_kwh"] = {
        "2026-01": 210
    }
    simulation = Simulation(situation=electricity_situation)

    np.testing.assert_array_equal(
        simulation.calculate("electricity_consumption_kwh", "2025-12"), [-1]
    )
    np.testing.assert_array_equal(
        simulation.calculate("electricity_consumption_kwh", "2026-02"), [210]
    )
    np.testing.assert_array_equal(
        simulation.calculate("electricity_consumption_kwh", 2026), [2520]
    )


def test_an_annual_total_conflicting_with_all_twelve_months_raises(
    electricity_situation,
):
    electricity_situation["households"]["home"]["electricity_consumption_kwh"] = {
        **{f"2026-{month:02}": 100 for month in range(1, 13)},
        2026: 1300,
    }

    with pytest.raises(
        ValueError, match="Inconsistent input: variable electricity_consumption_kwh"
    ):
        Simulation(situation=electricity_situation)


def test_an_annual_flow_read_for_a_month_is_divided_by_twelve():
    simulation = Simulation(
        situation={"people": {"a": {"employment_income": {2026: 1200}}}}
    )

    np.testing.assert_array_equal(
        simulation.calculate("employment_income", 2026), [1200]
    )
    np.testing.assert_array_equal(
        simulation.calculate("employment_income", "2026-01"), [100]
    )
    np.testing.assert_array_equal(
        simulation.calculate_divide("employment_income", "2026-03"), [100]
    )


def test_a_year_read_for_a_monthly_stock_uses_its_last_month():
    stock = "ebr_energy_bills_credit_eligible"
    simulation = Simulation(
        situation={
            "people": {"a": {}},
            "households": {
                "home": {
                    "members": ["a"],
                    stock: {"2026-01": True, "2026-02": False, "2026-12": True},
                }
            },
        }
    )

    np.testing.assert_array_equal(simulation.calculate_add(stock, 2026), [2])
    np.testing.assert_array_equal(simulation.calculate(stock, 2026), [True])


def test_a_month_read_for_an_annual_stock_keeps_its_full_value():
    simulation = Simulation(
        situation={
            "people": {"a": {}},
            "household": {"members": ["a"], "savings": {2026: 1200}},
        }
    )

    np.testing.assert_array_equal(
        simulation.calculate_divide("savings", "2026-01"), [100]
    )
    np.testing.assert_array_equal(simulation.calculate("savings", "2026-01"), [1200])


@pytest.mark.parametrize(
    "method,variable,period,message",
    [
        ("calculate_add", "employment_income", "2026-01", "DIVIDE option"),
        (
            "calculate_divide",
            "electricity_consumption_kwh",
            "2026-01",
            "only variables defined yearly",
        ),
    ],
)
def test_explicit_calculation_options_explain_unsupported_conversions(
    method, variable, period, message
):
    simulation = Simulation(situation={"people": {"a": {}}})

    with pytest.raises(ValueError, match=message):
        getattr(simulation, method)(variable, period)


@pytest.fixture(scope="module")
def simulation_with_multiple_groups():
    return Simulation(
        situation={
            "people": {
                "a": {"employment_income": {2026: 100}},
                "b": {"employment_income": {2026: 200}},
                "c": {"employment_income": {2026: 400}},
            },
            "benunits": {
                "couple": {"members": ["a", "b"]},
                "single": {"members": ["c"]},
            },
            "households": {
                "home": {"members": ["a", "b", "c"], "rent": {2026: 1200}},
            },
        }
    )


@pytest.mark.parametrize(
    "variable,target,expected",
    [
        ("employment_income", "person", [100, 200, 400]),
        ("employment_income", "household", [700]),
        ("employment_income", "benunit", [300, 400]),
        ("rent", "person", [1200, 1200, 1200]),
        ("rent", "benunit", [800, 400]),
    ],
)
def test_calculate_maps_to_the_requested_entity(
    simulation_with_multiple_groups, variable, target, expected
):
    np.testing.assert_array_equal(
        simulation_with_multiple_groups.calculate(variable, 2026, map_to=target),
        expected,
    )


def test_plural_mapping_keys_raise_a_key_error(simulation_with_multiple_groups):
    with pytest.raises(KeyError, match="households"):
        simulation_with_multiple_groups.calculate(
            "employment_income", 2026, map_to="households"
        )


@pytest.mark.parametrize(
    "situation,path",
    [
        (
            {"people": {"a": {"employment_incom": {2026: 600}}}},
            ("people", "a", "employment_incom"),
        ),
        ({"people": {"a": {"rent": {2026: 600}}}}, ("people", "a", "rent")),
        ({"people": {"a": {}}, "benunitz": {}}, ("benunitz",)),
        (
            {"people": {"a": {}}, "households": {"home": {"members": ["a", "b"]}}},
            ("households", "home", "members"),
        ),
        (
            {"people": {"a": {}}, "households": {"home": {"members": ["a", "a"]}}},
            ("households", "home", "members"),
        ),
    ],
)
def test_invalid_situations_identify_the_offending_key(situation, path):
    with pytest.raises(SituationParsingError) as error:
        Simulation(situation=situation)

    messages = error.value.error
    for key in path:
        messages = messages[key]
    assert isinstance(messages, str)


def test_calculate_names_an_unknown_variable(simulation_with_multiple_groups):
    with pytest.raises(ValueError, match="employment_incom"):
        simulation_with_multiple_groups.calculate("employment_incom", 2026)


@pytest.mark.parametrize(
    "situation,path",
    [
        ({"employment_income": {"2026-01": 600}}, ("employment_income", "2026-01")),
        (
            {
                "people": {"a": {}},
                "household": {"members": ["a"], "savings": {"2026-03": 600}},
            },
            ("households", "household", "savings", "2026-03"),
        ),
        (
            {"electricity_consumption_kwh": {"2026-01-15": 210}},
            ("electricity_consumption_kwh", "2026-01-15"),
        ),
    ],
)
def test_situations_reject_inputs_shorter_than_the_definition_period(situation, path):
    with pytest.raises(SituationParsingError) as error:
        Simulation(situation=situation)

    message = error.value.error
    for key in path:
        message = message[key]
    assert "Use" in message
    assert "2026" in message


def test_matching_month_keys_allow_each_household_to_keep_its_own_total():
    simulation = Simulation(
        situation={
            "people": {"a": {}, "b": {}},
            "households": {
                "first": {
                    "members": ["a"],
                    "electricity_consumption_kwh": {2026: 1200, "2026-01": 210},
                },
                "second": {
                    "members": ["b"],
                    "electricity_consumption_kwh": {2026: 1200, "2026-01": 100},
                },
            },
        }
    )

    variable = "electricity_consumption_kwh"
    np.testing.assert_array_equal(simulation.calculate(variable, "2026-01"), [210, 100])
    np.testing.assert_array_equal(simulation.calculate(variable, "2026-02"), [90, 100])
    np.testing.assert_array_equal(simulation.calculate(variable, 2026), [1200, 1200])
