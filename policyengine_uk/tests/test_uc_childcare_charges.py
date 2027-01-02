"""Whose childcare costs Universal Credit pays (issue #3500).

UC Regs 2013 reg. 33(1)(a): a child, or a qualifying young person before the 1
September after their 16th birthday, for whom the claimant is responsible.
Reg. 4(6)(a): not one whom a local authority looks after. SR 2016/216 regs 34
and 4 say the same in Northern Ireland.

By hand in 2025-26: 85% of 6,000 is 5,100 for the family's own child of 3, and
nothing for a foster child of 3 or a dependant of 17.
"""

import numpy as np
import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from policyengine_uk import Simulation

ELEMENT = "uc_childcare_element"
FOSTERED = "is_looked_after_by_local_authority"
REGIONS = ["LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]
YEAR = 2025


def simulate(families, year=YEAR):
    """Each family is (adults, [(facts, costs)] for each child, region)."""
    people, benunits, households = {}, {}, {}
    for i, (adults, children, region) in enumerate(families):
        members = [f"a{i}_{j}" for j in range(adults)]
        for name in members:
            people[name] = {"age": {year: 40}, "employment_income": {year: 12_000}}
        for j, (facts, costs) in enumerate(children):
            people[f"c{i}_{j}"] = {
                **{fact: {year: value} for fact, value in facts.items()},
                "childcare_expenses": {year: costs},
            }
            members.append(f"c{i}_{j}")
        people[f"o{i}"] = {"age": {year: 30}}
        people[f"oc{i}"] = {"age": {year: 3}, "childcare_expenses": {year: 1_000}}
        for name, group in [(f"b{i}", members), (f"ob{i}", [f"o{i}", f"oc{i}"])]:
            benunits[name] = {"members": group, "would_claim_uc": {year: True}}
        households[f"h{i}"] = {
            "members": [*members, f"o{i}", f"oc{i}"],
            "region": {year: region},
        }
    return Simulation(
        situation={"people": people, "benunits": benunits, "households": households}
    )


@pytest.mark.parametrize("region", REGIONS)
def test_each_child(region):
    own = ({"age": 6}, 0)
    cases = [
        ([own, ({"age": 3}, 6_000)], 5_100),
        ([own, ({"age": 3, FOSTERED: True}, 6_000)], 0),
        ([({"age": 3, FOSTERED: True}, 6_000)], 0),
        ([own, ({"age": 3, FOSTERED: True}, 6_000), ({"age": 4}, 2_000)], 1_700),
        ([own, ({"age": 17}, 6_000)], 0),
        ([own, ({"age": 15}, 6_000)], 5_100),
        ([own, ({"age": 3}, -500)], 0),
        ([own], 0),
    ]
    families = [(adults, kids, region) for kids, _ in cases for adults in (1, 2)]
    paid = simulate(families).calculate(ELEMENT, YEAR)[::2]
    np.testing.assert_allclose(
        paid, [amount for _, amount in cases for _ in range(2)], atol=0.01
    )


def test_the_first_of_september_after_the_sixteenth_birthday():
    """Turning 16 on 31 August 2024 ends it on 1 September 2024, before
    2025-26. Turning 16 a day later ends it on 1 September 2025."""
    # Reg 33 covers 5/12 of £5,100 in the year of the boundary.
    born = [(20080831, 0), (20080901, 2_125), (20090831, 2_125), (20090901, 5_100)]
    families = [
        (
            1,
            [
                ({"age": 6}, 0),
                ({"date_of_birth": day, "age": 17 if day < 20090101 else 16}, 6_000),
            ],
            "WALES",
        )
        for day, _ in born
    ]
    paid = simulate(families).calculate(ELEMENT, YEAR)[::2]
    np.testing.assert_allclose(paid, [amount for _, amount in born], atol=0.01)


def test_costs_entered_for_the_parent_still_count():
    simulation = simulate([(1, [({"age": 3}, 0)], "LONDON")])
    simulation.set_input("childcare_expenses", YEAR, [6_000, 0, 0, 0])
    assert simulation.calculate(ELEMENT, YEAR)[0] == pytest.approx(5_100, abs=0.01)


def test_scottish_council_tax_reduction_follows_the_element():
    """SSI 2021/249 reg. 78(3): nothing is deducted for a foster child."""
    fostered = {"age": 3, FOSTERED: True}
    families = [
        (1, [({"age": 6}, 0), (facts, 6_000)], "SCOTLAND")
        for facts in ({"age": 3}, fostered)
    ]
    simulation = simulate(families)
    deducted = simulation.calculate(
        "council_tax_reduction_working_age_childcare_deduction", YEAR
    )[::2]
    assert deducted[0] == pytest.approx(6_000, abs=1)
    assert deducted[1] == 0


CHILD = st.tuples(
    st.sampled_from(
        [{"age": a} for a in (0, 5, 12, 15, 17, 18)]
        + [{"age": a, FOSTERED: True} for a in (2, 15)]
    ),
    st.sampled_from([0, 1_000, 4_000]),
)


@settings(
    max_examples=6,
    deadline=None,
    derandomize=True,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.data_too_large],
)
@given(
    families=st.lists(
        st.tuples(
            st.integers(1, 2), st.lists(CHILD, max_size=3), st.sampled_from(REGIONS)
        ),
        min_size=15,
        max_size=30,
    ),
    year=st.sampled_from([2016, 2020, 2025]),
)
def test_drawn_families(families, year):
    paid = simulate(families, year).calculate(ELEMENT, year)[::2]
    expected = [
        0.85
        * sum(
            costs
            for facts, costs in children
            if facts["age"] < 16 and FOSTERED not in facts
        )
        for _, children, _ in families
    ]
    # 12,000 of costs never reaches the limit for two children, and one child
    # with 4,000 stays under the limit for one.
    np.testing.assert_allclose(paid, expected, atol=0.01)


def lone_parent(parent, children, region="LONDON", claims_uc=True):
    people = {
        str(i): {key: {YEAR: value} for key, value in facts.items()}
        for i, facts in enumerate([parent, *children])
    }
    return Simulation(
        situation={
            "people": people,
            "benunits": {
                "family": {"members": list(people), "would_claim_uc": {YEAR: claims_uc}}
            },
            "households": {
                "home": {
                    "members": list(people),
                    "region": {YEAR: region},
                    "council_tax": {YEAR: 2_000},
                }
            },
        }
    )


def test_pension_exhausts_uc_exactly():
    # Monthly pension equals 400.14 + 339 + 292.81 + 87.38. No earnings taper.
    sim = lone_parent(
        {"age": 57, "employment_income": 6_000, "private_pension_income": 13_431.96},
        [{"age": 12, "childcare_expenses": 1_233.60}, {"age": 6}],
        "SCOTLAND",
    )
    assert sim.calculate(ELEMENT, YEAR)[0] == pytest.approx(1_048.56, abs=0.01)
    assert sim.calculate("universal_credit", YEAR)[0] == 0
    assert sim.calculate("scottish_child_payment", YEAR).sum() == 0


@pytest.mark.parametrize("use_date", [False, True])
def test_supplied_september_status_matches_birthday(use_date):
    flag = "is_before_first_september_following_16th_birthday"
    parent = {"age": 35, "employment_income": 12_000}
    younger = {"age": 6}
    older = {"age": 17, "childcare_expenses": 1_200}
    if use_date:
        older["date_of_birth"] = 20080901
    else:
        parent[flag], younger[flag], older[flag] = False, True, True
    sim = lone_parent(parent, [younger, older])
    # 5/12 of £1,020 plus the unchanged £10,297.80 award.
    assert sim.calculate(ELEMENT, YEAR)[0] == pytest.approx(425, abs=0.001)
    assert sim.calculate("universal_credit", YEAR)[0] == pytest.approx(
        10_722.80, abs=0.001
    )


@pytest.mark.parametrize("cost", [6_000, 30_000])
def test_parent_costs_need_an_eligible_child(cost):
    sim = lone_parent(
        {"age": 35, "employment_income": 12_000, "childcare_expenses": cost},
        [{"age": 17}],
    )
    assert sim.calculate(ELEMENT, YEAR)[0] == 0


@pytest.mark.parametrize("older_cost, expected", [(30_000, 2_000), (0, 2_000)])
def test_scottish_non_uc_deduction_after_uc_ends(older_cost, expected):
    # SSI 2021/249 regs 38 and 77: the 17-year-old is past the cutoff.
    # Only the six-year-old counts: min(£2,000, £175 × 52) = £2,000.
    sim = lone_parent(
        {"age": 35, "employment_income": 43_000, "weekly_hours": 35},
        [
            {"age": 6, "childcare_expenses": 2_000},
            {"age": 17, "childcare_expenses": older_cost},
        ],
        "SCOTLAND",
    )
    assert sim.calculate("universal_credit", YEAR)[0] == 0
    deduction = sim.calculate(
        "council_tax_reduction_working_age_childcare_deduction", YEAR
    )
    assert deduction[0] == expected


def test_september_input_only_for_another_family():
    flag = "is_before_first_september_following_16th_birthday"
    sim = simulate(
        [
            (1, [({"age": 3}, 6_000)], "LONDON"),
            (1, [({"age": 16, flag: True}, 0)], "LONDON"),
        ]
    )
    assert sim.calculate(ELEMENT, YEAR)[0] == 5_100
    assert sim.calculate("universal_credit", YEAR)[0] == pytest.approx(
        6_229.80 + 5_100, abs=0.01
    )


def test_september_input_only_for_older_sibling():
    sim = lone_parent(
        {"age": 35, "employment_income": 12_000},
        [
            {"age": 3, "childcare_expenses": 6_000},
            {"age": 17, "is_before_first_september_following_16th_birthday": True},
        ],
    )
    assert sim.calculate(ELEMENT, YEAR)[0] == 5_100
    assert sim.calculate("universal_credit", YEAR)[0] == pytest.approx(
        10_297.80 + 5_100, abs=0.01
    )


def test_september_input_preserves_other_families_birthdays():
    flag = "is_before_first_september_following_16th_birthday"
    sim = simulate(
        [
            (1, [({"age": 6}, 0), ({"age": 17, "date_of_birth": day}, 1_200)], "WALES")
            for day in (20080831, 20080901)
        ]
        + [
            (1, [({"age": 16, flag: True}, 1_200)], "WALES"),
            (1, [({"age": 16, flag: False}, 1_200)], "WALES"),
        ]
    )
    # £1,200 x 85% x 5/12 for either child reaching the boundary.
    np.testing.assert_allclose(
        sim.calculate(ELEMENT, YEAR)[::2], [0, 425, 425, 0], atol=0.001
    )
    # A subsequent full-array input explicitly sets every row.
    sim.set_input(flag, YEAR, [False] * sim.persons.count)
    np.testing.assert_array_equal(sim.calculate(ELEMENT, YEAR), 0)


@pytest.mark.parametrize(
    "region, age, last_pay_with_uc, review_pay",
    [
        ("LONDON", 3, 30_792, 31_000),
        ("WALES", 3, 30_792, 31_000),
        ("SCOTLAND", 3, 31_824, 32_500),
        ("LONDON", 17, 41_065, 41_500),
        ("WALES", 17, 41_065, 41_500),
        ("SCOTLAND", 17, 42_241, 43_000),
    ],
)
def test_excluded_charges_at_uc_exit(region, age, last_pay_with_uc, review_pay):
    for pay in (last_pay_with_uc, last_pay_with_uc + 1, review_pay):
        sim = lone_parent(
            {"age": 35, "employment_income": pay, "weekly_hours": 35},
            [
                {"age": 6, "childcare_expenses": 2_000},
                {
                    "age": age,
                    FOSTERED: age == 3,
                    "childcare_expenses": 6_000 if age == 3 else 15_000,
                },
            ],
            region,
        )
        on_uc = pay == last_pay_with_uc
        assert (sim.calculate("universal_credit", YEAR)[0] > 0) == on_uc
        deduction = sim.calculate(
            "council_tax_reduction_working_age_childcare_deduction", YEAR
        )[0]
        # Scotland grosses up £1,700 and rounds £2,000 / 52 to £38.46.
        if on_uc:
            assert deduction == pytest.approx(
                38.46 * 52 if region == "SCOTLAND" else 0, abs=0.01
            )
        else:
            assert deduction == 2_000
        if pay == review_pay:
            assert sim.calculate("council_tax_reduction", YEAR)[0] == 0


@pytest.mark.parametrize("disabled", [False, True])
def test_non_uc_first_monday_after_birthday(disabled):
    # 2 September 2024 was a Monday. A birthday on that day puts
    # the following first Monday in 2025, inside the model year.
    age = 17 if disabled else 16
    year = 2025 - age
    families = [
        (
            1,
            [
                ({"age": 6}, 10_000),
                (
                    {
                        "age": age,
                        "date_of_birth": year * 10_000 + day,
                        "is_disabled_for_benefits": disabled,
                    },
                    2_000,
                ),
            ],
            "SCOTLAND",
        )
        for day in (901, 902)
    ]
    sim = simulate(families)
    sim.set_input("weekly_hours", YEAR, [35, 0, 0, 0, 0] * 2)
    sim.set_input(
        "council_tax_reduction_working_age_has_universal_credit", YEAR, [False] * 4
    )
    deduction = sim.calculate(
        "council_tax_reduction_working_age_childcare_deduction", YEAR
    )[::2]
    # One eligible charge is capped at £175 weekly. Two fit under £300.
    np.testing.assert_allclose(deduction, [175 * 52, 12_000], atol=0.01)


@pytest.mark.parametrize("sibling", [False, True])
def test_september_omissions_in_copies(sibling):
    flag = "is_before_first_september_following_16th_birthday"
    people = {
        "parent": {"age": 35, "employment_income": 14_000},
        "older": {
            "age": 17,
            "date_of_birth": 20080901,
            "childcare_expenses": 3_000 if sibling else 6_000,
        },
        "younger": {"age": 16, flag: True} if sibling else {"age": 6},
    }
    families = {"family": list(people)}
    if not sibling:
        people.update({"other": {"age": 40}, "child": {"age": 16, flag: True}})
        families["other"] = ["other", "child"]
    sim = Simulation(
        situation={
            "people": {
                name: {key: {YEAR: value} for key, value in facts.items()}
                for name, facts in people.items()
            },
            "benunits": {
                name: {"members": members, "would_claim_uc": {YEAR: True}}
                for name, members in families.items()
            },
            "households": {
                name: {"members": members, "region": {YEAR: "LONDON"}}
                for name, members in families.items()
            },
        }
    )
    # Only five months of the older child's costs meet regulation 33.
    expected = 9_418.02 + (2_550 if sibling else 5_100) * 5 / 12
    for copy in (sim.clone(), sim.get_branch("copy")):
        assert copy.calculate("universal_credit", YEAR)[0] == pytest.approx(
            expected, abs=0.01
        )
    # Income tax and NI take 28%, then UC tapers by 55% of the rest.
    assert sim.calculate("marginal_tax_rate", YEAR)[0] == pytest.approx(
        0.28 + 0.55 * 0.72, abs=0.00001
    )
    assert sim.calculate("cliff_gap", YEAR)[0] == 0


@pytest.mark.parametrize("region, expected", [("SCOTLAND", 7_000), ("WALES", 2_000)])
def test_non_uc_mobility_only_pip(region, expected):
    sim = lone_parent(
        {"age": 35, "employment_income": 60_000, "weekly_hours": 35},
        [
            {"age": 6, "childcare_expenses": 2_000},
            {
                "age": 16,
                "date_of_birth": 20090801,
                "pip_m": 1_500,
                "childcare_expenses": 5_000,
            },
        ],
        region,
        claims_uc=False,
    )
    assert sim.calculate("universal_credit", YEAR)[0] == 0
    deduction = "council_tax_reduction_working_age_childcare_deduction"
    assert sim.calculate(deduction, YEAR)[0] == expected


@pytest.mark.parametrize("subset", [False, True])
def test_september_omissions_in_household_subset(subset):
    from policyengine_uk.utils.household_subset import household_subset

    flag = "is_before_first_september_following_16th_birthday"
    family = ["parent", "young", "older"]
    other = ["other", "child"]
    sim = Simulation(
        situation={
            "people": {
                "parent": {"age": {YEAR: 35}, "employment_income": {YEAR: 42_000}},
                "young": {"age": {YEAR: 6}},
                "older": {
                    "age": {YEAR: 17},
                    "date_of_birth": {YEAR: 20080901},
                    "childcare_expenses": {YEAR: 6_000},
                },
                "other": {"age": {YEAR: 40}, "employment_income": {YEAR: 150_000}},
                "child": {"age": {YEAR: 16}, flag: {YEAR: True}},
            },
            "benunits": {
                "family": {
                    "members": family,
                    "would_claim_uc": {YEAR: True},
                    "uc_deduction_random_draw": {YEAR: 0.2},
                    "uc_latent_deduction_rate": {YEAR: 0.15},
                    "uc_deduction_combination": {YEAR: "ADVANCE_ONLY"},
                },
                "other": {"members": other, "would_claim_uc": {YEAR: True}},
            },
            "households": {
                "home": {"members": family, "region": {YEAR: "LONDON"}},
                "elsewhere": {"members": other, "region": {YEAR: "LONDON"}},
            },
        },
        reform={
            "gov.dwp.universal_credit.means_test.reduction_rate": {
                "2025-01-01.2100-12-31": 0.50
            }
        },
    )
    if subset:
        with household_subset(sim, "home", [True, True, True, False, False]) as homes:
            single = homes.simulation
            assert single.persons.count == 3
            for copy in (single, single.clone(), single.get_branch("copy")):
                # Five assessment periods at £425.
                assert copy.calculate(ELEMENT, YEAR)[0] == pytest.approx(
                    2_125, abs=0.001
                )
    else:
        # Without childcare the taper exhausts the award. Deductions
        # and the remaining award therefore run for five periods only.
        assert sim.calculate("uc_deductions", YEAR)[0] == pytest.approx(
            400.14 * 0.15 * 5, abs=0.001
        )
        assert sim.calculate("uc_award_carries_deductions", YEAR)[0]
        assert sim.calculate("universal_credit", YEAR)[0] == pytest.approx(
            3_987.35 * 5 / 12, abs=0.001
        )


@pytest.mark.parametrize(
    "year, region, deduction",
    [
        (2016, "SCOTLAND", 7_000),
        (2019, "SCOTLAND", 7_000),
        (2025, "SCOTLAND", 7_000),
        (2025, "WALES", 2_000),
    ],
)
def test_non_uc_mobility_only_dla(year, region, deduction):
    # Before Child Disability Payment, use the lower mobility category.
    mobility = (
        {"dla_m": {year: 1_500}}
        if year == 2025
        else {"dla_m_category": {year: "LOWER"}}
    )
    members = ["parent", "young", "older"]
    sim = Simulation(
        situation={
            "people": {
                "parent": {
                    "age": {year: 35},
                    "employment_income": {year: 24_000},
                    "weekly_hours": {year: 35},
                },
                "young": {"age": {year: 6}, "childcare_expenses": {year: 2_000}},
                "older": {
                    "age": {year: 16},
                    "date_of_birth": {year: (year - 16) * 10_000 + 801},
                    "childcare_expenses": {year: 5_000},
                    **mobility,
                },
            },
            "benunits": {
                "family": {"members": members, "would_claim_uc": {year: False}}
            },
            "households": {
                "home": {
                    "members": members,
                    "region": {year: region},
                    "council_tax": {year: 2_000},
                }
            },
        }
    )
    assert sim.calculate("universal_credit", year)[0] == 0
    name = "council_tax_reduction_working_age_childcare_deduction"
    assert sim.calculate(name, year)[0] == deduction
    if year in (2016, 2019):
        assert sim.calculate("council_tax_reduction", year)[0] == 2_000


def test_education_entered_only_for_another_family():
    sim = simulate(
        [
            (
                1,
                [({"age": 16, "current_education": "NOT_IN_EDUCATION"}, 1200)],
                "WALES",
            ),
            (1, [({"age": 16}, 1200)], "WALES"),
        ]
    )
    # The second pupil keeps the age-imputed non-advanced course.
    # Reg 24 gives £339 for five or twelve periods. Both lose childcare.
    np.testing.assert_allclose(
        sim.calculate("uc_child_element", YEAR)[::2], [1695, 4068], atol=0.001
    )
    np.testing.assert_allclose(
        sim.calculate(ELEMENT, YEAR)[::2], [425, 425], atol=0.001
    )
