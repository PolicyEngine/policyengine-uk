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

    np.testing.assert_array_equal(simulation.calculate("age", 2026), [20, 40, 21, 40])
    np.testing.assert_array_equal(simulation.calculate("rent", 2026), [900, 0, 900, 0])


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
