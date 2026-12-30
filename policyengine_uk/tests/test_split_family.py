import pytest

from policyengine_uk import Simulation


def test_split_family_rejected_at_construction():
    situation = {
        "people": {"0": {}, "1": {}, "2": {}, "3": {}},
        "benunits": {"b": {"members": ["0", "1"]}, "c": {"members": ["2", "3"]}},
        "households": {"x": {"members": ["0", "2"]}, "y": {"members": ["1", "3"]}},
    }
    with pytest.raises(ValueError) as error:
        Simulation(situation=situation)
    assert str(error.value) == (
        "Family 'b' has members in homes 'x' and 'y'. A family belongs to one home."
    )


@pytest.mark.parametrize("members", [["Jo", "Sam"], ["Sam", "Jo"]])
def test_one_split_family_beside_another_home(members):
    situation = {
        "people": {
            name: {"employment_income": {2026: 0}} for name in [*members, "Pat"]
        },
        "benunits": {"Pat": {"members": ["Pat"]}, "Green": {"members": members}},
        "households": {
            "Hill": {"members": ["Pat"]},
            "Oak": {"members": "Jo"},
            "Elm": {"members": "Sam"},
        },
    }
    with pytest.raises(ValueError) as error:
        Simulation(situation=situation)
    assert str(error.value) == (
        "Family 'Green' has members in homes 'Oak' and 'Elm'. A family belongs to one home."
    )


def test_empty_groups_and_unlisted_person():
    Simulation(
        situation={
            "people": {"Jo": {}, "Sam": {}, "Pat": {}},
            "benunits": {"Green": {"members": ["Jo", "Sam"]}, "Empty": {}},
            "households": {
                "Oak": {"members": ["Jo", "Sam"]},
                "Elm": {"members": ["Pat"]},
                "Hill": {},
            },
        }
    )
