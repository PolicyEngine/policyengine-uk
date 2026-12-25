import pytest

from policyengine_uk import Simulation


def adult():
    return {"age": {2025: 30}}


def test_named_benefit_unit_without_members():
    family = {"would_claim_uc": {2025: False}}
    simulation = Simulation(
        situation={"people": {"adult": adult()}, "benunits": {"family": family}}
    )
    assert simulation.calculate("esa_income", 2025).tolist() == [0]
    assert simulation.calculate("housing_benefit", 2025).tolist() == [0]
    assert simulation.calculate("benunit_weight", 2025).tolist() == [1]
    assert simulation.calculate("universal_credit", 2025).tolist() == [0]
    assert list(simulation.populations["benunit"].ids) == ["family"]
    assert "members" not in family


def test_singular_benefit_unit_without_members():
    simulation = Simulation(
        situation={
            "people": {"adult": adult()},
            "benunit": {"would_claim_uc": {2025: False}},
        }
    )
    assert simulation.calculate("would_claim_uc", 2025).tolist() == [False]
    assert simulation.calculate("esa_income", 2025).tolist() == [0]
    assert simulation.calculate("housing_benefit", 2025).tolist() == [0]
    assert simulation.calculate("benunit_weight", 2025).tolist() == [1]
    assert simulation.calculate("universal_credit", 2025).tolist() == [0]


def test_both_people_join_the_only_empty_unit():
    simulation = Simulation(
        situation={
            "people": {"a": adult(), "b": adult()},
            "benunits": {"family": {"members": []}},
        }
    )
    assert simulation.populations["benunit"].nb_persons().tolist() == [2]


@pytest.mark.parametrize("kind", ["benunits", "households"])
@pytest.mark.parametrize("other", [{}, {"members": ["a"]}])
def test_ambiguous_empty_group_names_the_group(kind, other):
    with pytest.raises(ValueError, match="vacant"):
        Simulation(
            situation={
                "people": {"a": adult(), "b": adult()},
                kind: {"vacant": {}, "other": other},
            }
        )


def test_household_without_members():
    simulation = Simulation(
        situation={
            "people": {"adult": adult()},
            "households": {"home": {"council_tax": {2025: 2000}}},
        }
    )
    assert list(simulation.populations["household"].ids) == ["home"]
    assert simulation.calculate("council_tax", 2025).tolist() == [2000]
    assert simulation.calculate("household_weight", 2025).tolist() == [1]


@pytest.mark.parametrize(
    "groups, counts",
    [
        ({}, [2]),
        ({"benunit": {"members": ["a", "b"]}}, [2]),
        (
            {"benunits": {"first": {"members": ["a"]}, "second": {"members": ["b"]}}},
            [1, 1],
        ),
    ],
)
def test_existing_memberships_are_unchanged(groups, counts):
    simulation = Simulation(
        situation={"people": {"a": adult(), "b": adult()}, **groups}
    )
    assert simulation.populations["benunit"].nb_persons().tolist() == counts
