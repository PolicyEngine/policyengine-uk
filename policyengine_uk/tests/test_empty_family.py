import numpy as np
import pytest

from policyengine_uk import Simulation


def adult():
    return {"age": {2025: 30}}


@pytest.mark.parametrize(
    "kind, identifier",
    [
        ("benunits", 1.0),
        ("households", np.array([1], dtype=np.dtype("i4").newbyteorder("S"))[0]),
    ],
)
def test_numeric_person_in_empty_group(kind, identifier):
    simulation = Simulation(
        situation={
            "people": {identifier: {"age": {2025: 35}}},
            kind: {"only": {}},
        }
    )
    # Twelve monthly UC payments less the annual TV licence.
    assert simulation.calculate("household_net_income", 2025).tolist() == pytest.approx(
        [12 * 400.14 - 174.50], abs=0.005
    )


@pytest.mark.parametrize(
    "dtype",
    [f"{order}{sign}{size}" for order in "<>" for sign in "iu" for size in (1, 2, 4, 8)]
    + ["f4", "f8", "U2"],
)
@pytest.mark.parametrize("empty", [False, True])
def test_group_identifiers(dtype, empty):
    parent, child = np.array([1, 2], dtype=dtype)
    members = {} if empty else {"members": [str(parent), str(child)]}
    simulation = Simulation(
        situation={
            "people": {parent: adult(), child: {"age": {2025: 8}}},
            "benunits": {"family": members.copy()},
            "households": {"home": members.copy()},
        }
    )
    for kind in ("benunit", "household"):
        assert simulation.populations[kind].nb_persons().tolist() == [2]


def test_mixed_identifier_types_keep_adjacent_large_integers_distinct():
    parent, child = 2**53, np.uint64(2**53 + 1)
    simulation = Simulation(
        situation={
            "people": {parent: adult(), child: {"age": {2025: 8}}},
            "benunits": {"family": {"members": [parent, str(child)]}},
            "households": {"home": {}},
        }
    )
    assert list(simulation.persons.ids) == ["9007199254740992", "9007199254740993"]
    for kind in ("benunit", "household"):
        assert simulation.populations[kind].nb_persons().tolist() == [2]


def test_mixed_numeric_group_links_follow_the_declared_ids():
    simulation = Simulation(situation={"people": {"a": adult(), "b": adult()}})
    simulation.build_from_ids(
        person_id=np.array([1, 2], dtype=">u4"),
        person_benunit_id=np.array([20, 10], dtype=">i8"),
        person_household_id=np.array([30.0, 40.0]),
        benunit_id=np.array([10.0, 20.0]),
        household_id=np.array([30, 40], dtype="<u2"),
    )
    assert simulation.populations["benunit"].members_entity_id.tolist() == [1, 0]
    assert simulation.populations["household"].members_entity_id.tolist() == [0, 1]


def test_two_people_keep_one_unit_when_names_overlap():
    # Overlapping names do not establish separate families.
    simulation = Simulation(
        situation={
            "people": {"a": adult(), "a_": adult()},
            "benunits": {"a": {}},
        }
    )
    units = simulation.populations["benunit"]
    assert list(units.ids) == ["a"]
    assert units.nb_persons().tolist() == [2]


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


def test_two_claimant_flags_keep_one_unit():
    # Claimant flags alone cannot distinguish partners from flatmates.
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
    assert simulation.populations["benunit"].nb_persons().tolist() == [2]
    assert simulation.calculate("universal_credit", 2025).sum() == pytest.approx(
        12 * 628.10, abs=0.01
    )


@pytest.mark.parametrize(
    "family, homes",
    [
        ({"is_married": {2025: True}, "is_couple": {2025: False}}, {}),
        ({"is_married": {2025: True}}, {"households": {}}),
        ({"is_married": {2025: True, 2026: False}}, {}),
    ],
)
def test_marriage_entries_alone_do_not_split_a_family(family, homes):
    # No members are listed in different homes.
    simulation = Simulation(
        situation={
            "people": {"a": adult(), "b": adult()},
            "benunits": {"family": family},
            **homes,
        }
    )
    assert simulation.populations["benunit"].nb_persons().tolist() == [2]


def test_excluded_partner_stays_in_the_named_family():
    # Claimant status does not determine membership.
    simulation = Simulation(
        situation={
            "people": {
                "a": adult(),
                "b": {**adult(), "is_claimant_or_partner": {2025: False}},
            },
            "benunits": {"family": {"is_married": {2025: True}}},
        }
    )
    assert simulation.populations["benunit"].nb_persons().tolist() == [2]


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


@pytest.mark.parametrize("count, total", [(2, 7537.20), (3, 14405.04)])
def test_only_three_adults_in_one_home_trigger_single_awards(count, total):
    # Two adults may be partners, so keep Core’s couple award.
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
        total, abs=0.01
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
    # The first person keeps the named unit after a split.
    assert simulation.populations["benunit"].nb_persons().tolist() == [1] * len(people)


@pytest.mark.parametrize(
    "ages, flag, earnings",
    [
        ((35, 33, 5), {}, 12000),
        ((np.int64(40), np.int64(8)), {}, 0),
        ((np.float32(40), np.float32(8)), {}, 0),
        ((None, 8), {}, 0),
        ((40, 18), {}, 0),
        ((35, 33, 18), {"is_married": {2025: True}}, 12000),
        ((70, 68), {}, 0),
        ((35, 33), {}, 0),
        *(
            ((35, 33), {"is_couple": {2025: value}}, 0)
            for value in (np.True_, 1, "true")
        ),
        ((35, 33, 18), {"is_couple": {2025: True}}, 12000),
    ],
)
def test_unlisted_family_matches_listed_family(ages, flag, earnings):
    people = {
        str(i): {"age": {2025: age}} if age is not None else {}
        for i, age in enumerate(ages)
    }
    people["0"]["employment_income"] = {2025: earnings}
    if ages[-1] == 18:
        people[str(len(ages) - 1)]["current_education"] = {2025: "UPPER_SECONDARY"}
    home = {
        "members": list(people),
        "region": {2025: "LONDON"},
        "tenure_type": {2025: "RENT_FROM_COUNCIL"},
        "rent": {2025: 6000},
        "council_tax": {2025: 1200},
    }
    situation = {"people": people, "households": {"home": home}}
    listed = Simulation(
        situation={
            **situation,
            "benunits": {"family": {**flag, "members": list(people)}},
        }
    )
    inferred = Simulation(situation={**situation, "benunits": {"family": flag}})
    for variable in (
        "household_net_income",
        "universal_credit",
        "esa_income",
        "housing_benefit",
        "benunit_weight",
    ):
        expected = listed.calculate(variable, 2025).tolist()
        assert inferred.calculate(variable, 2025).tolist() == pytest.approx(
            expected, abs=0.01
        )


@pytest.mark.parametrize(
    "third_age, sizes",
    [
        ({2025: 19, 2026: 20}, [3]),
        ({2025: 20, 2026: 19}, [3]),
        ({2025: np.int64(20), 2026: 21}, [1, 1, 1]),
    ],
)
def test_couple_with_grown_child_across_years(third_age, sizes):
    people = {
        "parent": {"age": {2025: 45, 2026: 46}},
        "partner": {"age": {2025: 46, 2026: 47}},
        "child": {"age": third_age},
    }
    sim = Simulation(
        situation={"people": people, "benunit": {"is_married": {2025: True}}}
    )
    assert sim.populations["benunit"].nb_persons().tolist() == sizes


def test_first_person_keeps_family_inputs_across_axes_and_simulations():
    family = {"would_claim_uc": {2025: False}}
    people = {"b": adult(), "a": adult()}
    situation = {"people": people, "benunits": {"a": family}}
    split = Simulation(
        situation={
            **situation,
            "households": {"one": {"members": ["b"]}, "two": {"members": ["a"]}},
            "axes": [
                [
                    dict(
                        name="employment_income",
                        period="2025",
                        min=0,
                        max=1000,
                        count=2,
                    )
                ]
            ],
        }
    )
    together = Simulation(situation=situation)
    assert together.calculate("universal_credit", 2025).tolist() == pytest.approx(
        [0], abs=0.01
    )
    assert split.calculate("would_claim_uc", 2025).tolist() == [False, True] * 2
    for variable in ("benunit_weight", "esa_income", "housing_benefit"):
        assert np.isfinite(split.calculate(variable, 2025)).all()
    assert "members" not in family


def test_duplicate_person_names_after_string_conversion():
    with pytest.raises(ValueError, match="distinct"):
        Simulation(
            situation={
                "people": {0.1: adult(), np.float32(0.1): adult()},
                "benunits": {"family": {}},
                "households": {"home": {}},
            }
        )
