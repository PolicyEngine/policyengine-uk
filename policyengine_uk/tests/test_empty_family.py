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


@pytest.mark.parametrize(
    "person, homes",
    [
        ({}, {}),
        ({"age": {2025: 17}}, {}),
        ({"age": {2025: 17, 2026: 18}}, {}),
        (adult(), {"households": {}}),
    ],
)
def test_only_person_keeps_named_family_inputs(person, homes):
    simulation = Simulation(
        situation={
            "people": {"a": person},
            "benunits": {"family": {"would_claim_uc": {2025: False}}},
            **homes,
        }
    )
    family = simulation.populations["benunit"]
    assert list(family.ids) == ["family"]
    assert family.nb_persons().tolist() == [1]
    assert simulation.calculate("would_claim_uc", 2025).tolist() == [False]
    assert simulation.calculate("esa_income", 2025).tolist() == [0]
    assert simulation.calculate("benunit_weight", 2025).tolist() == [1]


def test_two_claimants_can_be_unrelated():
    people = {
        name: {**adult(), "is_claimant_or_partner": {2025: True}} for name in "ab"
    }
    simulation = Simulation(
        situation={
            "people": people,
            "benunits": {"family": {}},
            "households": {"home": {"members": ["a", "b"], "region": {2025: "LONDON"}}},
        }
    )
    assert simulation.populations["benunit"].nb_persons().tolist() == [0, 1, 1]
    assert simulation.calculate("universal_credit", 2025).sum() == pytest.approx(
        2 * 12 * 400.14, abs=0.005
    )


@pytest.mark.parametrize(
    "family, homes",
    [
        ({"is_married": {2025: True}, "is_couple": {2025: False}}, {}),
        ({"is_married": {2025: True}}, {"households": {}}),
        ({"is_married": {2025: True, 2026: False}}, {}),
    ],
)
def test_marriage_requires_one_home_and_consistent_inputs(family, homes):
    simulation = Simulation(
        situation={
            "people": {"a": adult(), "b": adult()},
            "benunits": {"family": family},
            **homes,
        }
    )
    assert simulation.populations["benunit"].nb_persons().tolist() == [0, 1, 1]


def test_marriage_does_not_override_an_excluded_partner():
    simulation = Simulation(
        situation={
            "people": {
                "a": adult(),
                "b": {**adult(), "is_claimant_or_partner": {2025: False}},
            },
            "benunits": {"family": {"is_married": {2025: True}}},
        }
    )
    assert simulation.populations["benunit"].nb_persons().tolist() == [0, 1, 1]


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


@pytest.mark.parametrize(
    "marker",
    [
        {"is_couple": {2025: True}},
        {"relation_type": {"2025": "COUPLE"}},
        {"is_married": {2025: True}},
    ],
)
def test_both_people_join_the_only_empty_unit(marker):
    simulation = Simulation(
        situation={
            "people": {"a": adult(), "b": adult()},
            "benunits": {"family": {"members": [], **marker}},
        }
    )
    assert simulation.populations["benunit"].nb_persons().tolist() == [2]
    assert simulation.calculate("universal_credit", 2025).tolist() == pytest.approx(
        [7537.20], abs=0.005
    )


@pytest.mark.parametrize("kind", ["benunits", "households"])
@pytest.mark.parametrize("other", [{}, {"members": ["a"]}])
def test_ambiguous_empty_group_keeps_core_memberships(kind, other):
    simulation = Simulation(
        situation={
            "people": {"a": adult(), "b": adult()},
            kind: {"vacant": {}, "other": other},
        }
    )
    population = simulation.populations[kind[:-1]]
    sizes = dict(zip(population.ids, population.nb_persons()))
    if other:
        assert sizes == {"vacant": 0, "other": 1, "b": 1}
    else:
        assert sizes == {"vacant": 0, "other": 0, "a": 1, "b": 1}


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
    assert simulation.calculate("household_net_income", 2025).tolist() == pytest.approx(
        [2627.18], abs=0.005
    )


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


@pytest.mark.parametrize(
    "ages, earnings, expected_uc, expected_net",
    [
        ((30, 30), 0, 9603.36, [4627.18, 4627.18]),
        ((55, 25), 40000, 4801.68, [4627.18, 32145.10]),
    ],
)
def test_empty_unit_keeps_awards_in_separate_homes(
    ages, earnings, expected_uc, expected_net
):
    # Single UC = 12 * £400.14. Each home pays £174.50 for TV.
    # £40,000 less 28% tax and NI on £27,430, less TV = £32,145.10.
    simulation = Simulation(
        situation={
            "people": {
                "a": {"age": {2025: ages[0]}},
                "b": {"age": {2025: ages[1]}, "employment_income": {2025: earnings}},
            },
            "households": {
                "first": {"members": ["a"], "region": {2025: "LONDON"}},
                "second": {"members": ["b"], "region": {2025: "LONDON"}},
            },
            "benunits": {"family": {}},
        }
    )
    uc = simulation.calculate("universal_credit", 2025).sum()
    net = simulation.calculate("household_net_income", 2025)
    assert [uc, *net] == pytest.approx([expected_uc, *expected_net], abs=0.005)


@pytest.mark.parametrize("count, total", [(2, 9603.36), (3, 14405.04)])
def test_unrelated_adults_in_one_home_keep_single_awards(count, total):
    people = {str(i): adult() for i in range(count)}
    simulation = Simulation(
        situation={
            "people": people,
            "households": {
                "home": {"members": list(people), "region": {2025: "LONDON"}}
            },
            "benunits": {"family": {}},
        }
    )
    assert simulation.calculate("universal_credit", 2025).sum() == pytest.approx(
        total, abs=0.005
    )


def test_parent_and_child_join_the_empty_unit():
    simulation = Simulation(
        situation={
            "people": {"parent": adult(), "child": {"age": {"2025": 8}}},
            "benunits": {"family": {}},
            "households": {"home": {}},
        }
    )
    for kind in ("benunit", "household"):
        assert simulation.populations[kind].nb_persons().tolist() == [2]


@pytest.mark.parametrize(
    "names, members", [("ab", ["a"]), ("01", 0), ("abc", ["a", "b", "c"])]
)
def test_couple_marker_cannot_join_separate_homes_or_a_third_adult(names, members):
    people = {name: adult() for name in names}
    simulation = Simulation(
        situation={
            "people": people,
            "households": {"home": {"members": members}},
            "benunits": {"family": {"is_couple": {2025: True}}},
        }
    )
    assert simulation.populations["benunit"].nb_persons().tolist() == [0] + [1] * len(
        people
    )
