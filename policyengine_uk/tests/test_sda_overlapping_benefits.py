"""Severe Disablement Allowance after the overlapping benefits rules (#3409).

SI 1979/597 reg. 4(5)(a) takes a contributory benefit off a non-contributory
one, for the weeks both are payable. Reg. 6(1) and Schedule 1 para. 4 take off
a war widow's or widower's pension. Additional pension stays (reg. 4(2)(f)).

The rates are the basic rate plus the highest age-related addition in SSCBA
1992 Schedule 4 Part III, typed in from each April's text. The model gives
every recipient that addition. In 2026-27 a year is £119.35 x 52 = £6,206.20.
"""

import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st
from policyengine_core.reforms import Reform

from policyengine_uk import Simulation

WEEKLY_RATE = {
    2015: 74.65 + 11.15,
    2016: 74.65 + 11.15,
    2017: 75.40 + 11.25,
    2018: 77.65 + 11.60,
    2019: 79.50 + 11.90,
    2020: 80.85 + 12.10,
    2021: 81.25 + 12.15,
    2022: 83.75 + 12.55,
    2023: 92.20 + 13.80,
    2024: 98.40 + 14.70,
    2025: 100.05 + 14.95,
    2026: 103.85 + 15.50,
}
FULL = 6_206.20
OVERLAPPING = [
    "state_pension",
    "incapacity_benefit",
    "maternity_allowance",
    "jsa_contrib",
    "esa_contrib",
    "widowed_parents_allowance",
    "war_widows_pension",
]
REGIONS = ["LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]
CARER = {"age": 50, "care_hours": 40, "sda_reported": 1}


class abolish_sda(Reform):
    def apply(self):
        self.neutralize_variable("sda")


def simulate(people, year=2026, reform=None, together=False):
    """People who each live alone, one nation after another, or together in one
    home as separate families."""
    names = [f"p{i}" for i in range(len(people))]
    homes = [names] if together else [[name] for name in names]
    return Simulation(
        situation={
            "people": {
                name: {key: {year: value} for key, value in person.items()}
                for name, person in zip(names, people)
            },
            "benunits": {f"b{name}": {"members": [name]} for name in names},
            "households": {
                f"h{i}": {"members": home, "region": {year: REGIONS[i % 4]}}
                for i, home in enumerate(homes)
            },
        },
        reform=reform,
    )


def allowance(people, year=2026, **options):
    people = [{"age": 50, "sda_reported": 1, **person} for person in people]
    return list(simulate(people, year, **options).calculate("sda", year))


def carer_benefits(people, reform=None):
    simulation = simulate(people, reform=reform)
    return list(
        simulation.calculate("carers_allowance", 2026)
        + simulation.calculate("carer_support_payment", 2026)
    )


@pytest.mark.parametrize("year", sorted(WEEKLY_RATE))
@pytest.mark.parametrize("name", OVERLAPPING)
def test_each_benefit_comes_off_in_every_year_and_nation(name, year):
    full = WEEKLY_RATE[year] * 52
    # Nothing, part of the award, a penny less than it, and exactly the award.
    cases = [(0, full), (1_000, full - 1_000), (full - 0.01, 0.01), (full, 0)]
    people = [{name: amount} for amount, _ in cases for _ in REGIONS]
    expected = [left for _, left in cases for _ in REGIONS]
    if name == "war_widows_pension":
        # Northern Ireland's own rule is still to be read (#3426).
        expected[3::4] = [full] * 4
    result = allowance(people, year)
    assert result == pytest.approx(expected, abs=0.004)
    if name != "war_widows_pension":
        assert result[-4:] == [0] * 4


def test_a_pensioner_gets_the_pension_and_pension_credit_instead():
    # £9,000 of State Pension is more than the allowance. The guarantee is
    # £238 x 52 = £12,376, so Pension Credit is £12,376 - £9,000 = £3,376.
    person = {"age": 75, "state_pension_reported": 9_000}
    simulation = simulate([person, {**person, "sda_reported": 100}])
    assert list(simulation.calculate("sda", 2026)) == [0, 0]
    assert list(simulation.calculate("pension_credit", 2026)) == pytest.approx(
        [3_376, 3_376], abs=0.01
    )


def test_what_does_not_reduce_the_allowance():
    people = [
        {"iidb": 3_000, "afcs": 3_000, "private_pension_income": 3_000},
        {
            "age": 85,
            "basic_state_pension": 2_000,
            "additional_state_pension": 3_000,
        },
        # A negative amount doesn't offset another benefit.
        {"incapacity_benefit": -5_000, "maternity_allowance": 5_000},
        {"sda_reported": 0, "incapacity_benefit": 3_000},
        {"sda_reported": -5},
    ]
    expected = [FULL, FULL - 2_000, FULL - 5_000, 0, 0]
    assert allowance(people) == pytest.approx(expected, abs=0.01)
    # Another family in the same home has the pension.
    people = [{}, {"age": 75, "sda_reported": 0, "state_pension": 12_000}]
    assert allowance(people, together=True) == pytest.approx([FULL, 0], abs=0.01)


def test_a_state_pension_that_starts_in_the_year_leaves_the_weeks_before_it():
    # Born 6 June 1960: State Pension age is 66 and 3 months, 6 September 2026.
    # Five months come before it: 5/12 x £6,206.20 = £2,585.92. The other seven
    # are £3,620.28, the most that the pension can take.
    born = {"age": 66, "date_of_birth": 19600606}
    people = [
        {**born, "state_pension_reported": amount}
        for amount in (0, 1_000, 3_620.27, 3_620.28, 3_620.29, 9_000)
    ]
    expected = [FULL, 5_206.20, 2_585.93, 2_585.92, 2_585.92, 2_585.92]
    assert allowance(people) == pytest.approx(expected, abs=0.006)
    # £1,000 of another benefit all year comes off as well.
    assert allowance(
        [{**born, "state_pension_reported": 9_000, "esa_contrib": 1_000}]
    ) == pytest.approx([1_585.92], abs=0.01)
    # A pension entered for someone under pension age all year is for all of it.
    assert allowance([{"age": 60, "state_pension": 9_000}]) == [0]


@pytest.mark.parametrize(
    "benefits, weeks, left",
    [
        # New State Pension of £241.30 for the last 20 weeks: 32 x £119.35.
        ({"state_pension_reported": 4_826}, 20, 3_819.20),
        # With a protected payment, £391.30.
        ({"state_pension_reported": 7_826}, 20, 3_819.20),
        # 39 weeks of Maternity Allowance at £150: 13 x £119.35.
        ({"maternity_allowance": 5_850}, 39, 1_551.55),
        # 26 weeks at £95.55: 26 x £119.35 + 26 x £23.80.
        ({"jsa_contrib": 2_484.30}, 26, 3_721.90),
        # Incapacity Benefit of £247.25 for 24 weeks: 28 x £119.35.
        ({"incapacity_benefit": 5_934}, 24, 3_341.80),
        # A day is a seventh of a week (reg. 14).
        ({"maternity_allowance": 150 / 7}, 1 / 7, FULL - 119.35 / 7),
        ({"incapacity_benefit": 9_000}, 60, 0),
        ({"incapacity_benefit": 9_000}, 0, FULL),
        ({"incapacity_benefit": 9_000}, -5, FULL),
        # Two benefits in the same 10 weeks: 10 x (£119.35 - £100).
        ({"incapacity_benefit": 500, "jsa_contrib": 500}, 10, 5_206.20),
    ],
)
def test_the_weeks_entered_leave_the_other_weeks(benefits, weeks, left):
    person = {"age": 75, "sda_overlapping_benefit_weeks": weeks, **benefits}
    assert allowance([person] * 4) == pytest.approx([left] * 4, abs=0.02)


def test_the_weeks_of_a_war_widows_pension():
    # £314.02 for 15 weeks: 37 x £119.35. £100 for 10 weeks: £1,000 less.
    people = [
        {"war_widows_pension": 314.02 * 15, "war_widows_pension_weeks": 15},
        {"war_widows_pension": 1_000, "war_widows_pension_weeks": 10},
        {"war_widows_pension": 314.02 * 15},
    ]
    expected = [4_415.95, 5_206.20, FULL - 4_710.30]
    assert allowance(people) == pytest.approx(expected, abs=0.01)


def test_the_weeks_apply_to_the_year_they_are_entered_for():
    simulation = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {2026: 50, 2027: 51},
                    "sda_reported": {2026: 1, 2027: 1},
                    "incapacity_benefit": {2026: 9_000, 2027: 9_000},
                    "sda_overlapping_benefit_weeks": {2026: 26},
                },
                "q": {"age": {2026: 50}, "sda_reported": {2026: 1}},
            }
        }
    )
    assert simulation.calculate("sda", 2026)[0] == pytest.approx(3_103.10, abs=0.01)
    assert list(simulation.calculate("sda_overlapping_benefit_weeks", 2026)) == [26, 52]
    assert simulation.calculate("sda", 2027)[0] == 0


@settings(
    max_examples=5,
    deadline=None,
    derandomize=True,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.data_too_large],
)
@given(
    year=st.sampled_from(sorted(WEEKLY_RATE)),
    cases=st.lists(
        st.tuples(
            st.sampled_from(OVERLAPPING[:-1]),
            st.integers(0, 52),
            st.floats(0, 2),
            st.booleans(),
        ),
        min_size=20,
        max_size=40,
    ),
)
def test_one_benefit_at_one_rate_against_the_weekly_rule(year, cases):
    """With the weeks entered the result is the law's. Without them, a benefit
    of up to twice the allowance ends no further from it than the full award."""
    rate = WEEKLY_RATE[year]
    people, right = [], []
    for name, weeks, share, _ in cases:
        people.append({name: round(share * rate, 2) * weeks})
        right.append(
            (52 - weeks) * rate + weeks * max(rate - round(share * rate, 2), 0)
        )
    dated = [
        {**person, "sda_overlapping_benefit_weeks": case[1]}
        for person, case in zip(people, cases)
    ]
    assert allowance(dated, year) == pytest.approx(right, abs=0.01)
    for paid, law in zip(allowance(people, year), right):
        assert abs(paid - law) <= rate * 52 - law + 0.01


def test_the_carer_benefits_do_not_come_back():
    # Reg. 12 takes the allowance off Carer's Allowance as it would be but for
    # these rules, and £119.35 is more than £86.45.
    people = [
        {**CARER, **benefits}
        for benefits in (
            {},
            {"esa_contrib": 2_000},
            {"war_widows_pension": 9_000},
            {"war_widows_pension": 188.15 * 40, "war_widows_pension_weeks": 40},
            {"maternity_allowance": 5_850, "sda_overlapping_benefit_weeks": 39},
        )
        for _ in REGIONS
    ]
    assert carer_benefits(people) == [0] * 20


@pytest.mark.parametrize("amount, left", [(0, 4_495.40), (2_000, 2_495.40)])
def test_an_amount_entered_is_the_one_the_carer_benefits_lose(amount, left):
    # £86.45 x 52 = £4,495.40.
    people = [{**CARER, "sda": amount}] * 4
    assert carer_benefits(people) == pytest.approx([left] * 4, abs=0.01)


def test_a_reform_to_the_allowance_reaches_the_carer_benefits():
    people = [CARER] * 4 + [{**CARER, "maternity_allowance": 1_000}] * 4
    assert carer_benefits(people, reform=abolish_sda) == pytest.approx(
        [4_495.40] * 4 + [3_495.40] * 4, abs=0.01
    )
    rate = {"gov.dwp.sda.maximum": {"2026": 20}}
    assert carer_benefits([CARER] * 4, reform=rate) == pytest.approx(
        [(86.45 - 20) * 52] * 4, abs=0.01
    )


@pytest.mark.parametrize("entered", [{}, {"sda_pre_overlap": FULL}])
def test_childcare_follows_entitlement_until_the_allowance_is_abolished(entered):
    # A parent out of work counts as working while entitled to the allowance
    # (SI 2015/448 reg. 13(1)(b)(ii)). £8,000 of costs brings £1,600. The war
    # widow's pension leaves none of the allowance to be paid.
    people = {
        "ill": {
            "age": {2026: 50},
            "sda_reported": {2026: 1},
            "war_widows_pension": {2026: 9_000},
            **{name: {2026: value} for name, value in entered.items()},
        },
        "worker": {"age": {2026: 45}, "employment_income": {2026: 55_000}},
        "child": {"age": {2026: 6}, "childcare_expenses": {2026: 8_000}},
    }
    members = list(people)
    situation = {
        "people": people,
        "benunits": {"family": {"members": members, "would_claim_tfc": {2026: True}}},
        "households": {"home": {"members": members, "region": {2026: "LONDON"}}},
    }
    now = Simulation(situation=situation)
    assert now.calculate("sda", 2026)[0] == 0
    assert now.calculate("tax_free_childcare", 2026).sum() == 1_600
    abolished = Simulation(situation=situation, reform=abolish_sda)
    assert abolished.calculate("tax_free_childcare", 2026).sum() == 0


def test_income_support_keeps_the_disability_premium():
    # Schedule 2 para. 7(1)(a) looks past the overlapping benefits rules. In
    # 2024-25 the allowance is £113.10 x 52 = £5,881.20, and Widowed Parent's
    # Allowance of as much leaves none of it. The amount for a lone parent is
    # (£90.50 + £42.50) x 52 = £6,916. After £10 a week off the widowed
    # parent's payment, Income Support is £6,916 - £5,361.20 = £1,554.80.
    members = ["parent", "child"]
    simulation = Simulation(
        situation={
            "people": {
                "parent": {
                    "age": {2024: 45},
                    "is_parent": {2024: True},
                    "income_support_reported": {2024: 4_706},
                    "sda_reported": {2024: 1},
                    "widowed_parents_allowance": {2024: 5_881.20},
                },
                "child": {"age": {2024: 3}},
            },
            "benunits": {
                "family": {
                    "members": members,
                    "would_claim_IS": {2024: True},
                    "would_claim_uc": {2024: False},
                }
            },
            "households": {"home": {"members": members}},
        }
    )
    assert simulation.calculate("sda", 2024)[0] == 0
    assert simulation.calculate("income_support_applicable_amount", 2024)[0] == 6_916
    assert simulation.calculate("income_support", 2024)[0] == pytest.approx(
        1_554.80, abs=0.01
    )


@pytest.mark.parametrize(
    "benefit, credit",
    [
        ({"esa_contrib_reported": 5_881.20}, 12_956.39),
        ({"esa_contrib_reported": 5_881.19}, 12_956.40),
        ({"war_widows_pension": 5_881.20}, 0),
    ],
)
def test_working_tax_credit_beside_contributory_esa(benefit, credit):
    # In a couple with children, 16 hours are enough if the other partner is
    # incapacitated (SI 2002/2005 regs 4(1) and 13(6)). Contributory ESA counts
    # after 28 weeks of entitlement to it or to Severe Disablement Allowance
    # (reg. 13(6)(h)), so it counts here when it leaves none of the allowance.
    # The most the credit can be in 2024-25 is £15,858.45. Income is £9,152 +
    # £5,881.20, and 41% of the part above £7,955 comes off. A war widow's
    # pension doesn't count, and the allowance itself has to be payable.
    ill = {"age": 45, "sda_reported": 1, **benefit}
    people = {
        "worker": {
            "age": 40,
            "hours_worked": 16 * 52,
            "employment_income": 9_152,
            "working_tax_credit_reported": 1,
        },
        "ill": ill,
        "older": {"age": 7, "childcare_expenses": 7_800},
        "younger": {"age": 5, "childcare_expenses": 7_800},
    }
    members = list(people)
    simulation = Simulation(
        situation={
            "people": {
                name: {key: {2024: value} for key, value in person.items()}
                for name, person in people.items()
            },
            "benunits": {
                "family": {"members": members, "would_claim_uc": {2024: False}}
            },
            "households": {"home": {"members": members, "region": {2024: "LONDON"}}},
        }
    )
    assert simulation.calculate("sda", 2024)[1] == pytest.approx(
        max(0, 5_881.20 - sum(benefit.values())), abs=0.01
    )
    assert simulation.calculate("working_tax_credit", 2024)[0] == pytest.approx(
        credit, abs=0.01
    )


@pytest.mark.parametrize("premium, credit", [(3_151.20, 15_367.68), (0, 0)])
def test_working_tax_credit_beside_a_premium_in_housing_benefit(premium, credit):
    # The war widow's pension takes the whole allowance. Housing Benefit with a
    # disability premium of 52 x £60.60 for the ill partner still lets 16 hours
    # count (SI 2002/2005 reg. 13(5)). The most the credit can be is £15,858.45,
    # and 41% of £9,152 - £7,955 comes off.
    year = 2024
    people = {
        "worker": {
            "age": 40,
            "hours_worked": 16 * 52,
            "employment_income": 9_152,
            "working_tax_credit_reported": 1,
        },
        "ill": {"age": 45, "sda_reported": 1, "war_widows_pension": 5_881.20},
        "older": {"age": 7, "childcare_expenses": 7_800},
        "younger": {"age": 5, "childcare_expenses": 7_800},
    }
    members = list(people)
    family = {
        "would_claim_uc": False,
        "housing_benefit": 6_000,
        "disability_premium": premium,
    }
    simulation = Simulation(
        situation={
            "people": {
                name: {key: {year: value} for key, value in person.items()}
                for name, person in people.items()
            },
            "benunits": {
                "family": {
                    "members": members,
                    **{key: {year: value} for key, value in family.items()},
                }
            },
            "households": {"home": {"members": members, "region": {year: "LONDON"}}},
        }
    )
    assert simulation.calculate("sda", year)[1] == 0
    assert simulation.calculate("working_tax_credit", year)[0] == pytest.approx(
        credit, abs=0.01
    )


@pytest.mark.parametrize("claims, credit", [(True, 15_367.68), (False, 0)])
def test_the_premium_counts_only_in_a_housing_benefit_claim(claims, credit):
    # As above, but the model works out the premium. Severe Disablement Allowance
    # brings it, and it counts where Housing Benefit is payable.
    year = 2024
    people = {
        "worker": {
            "age": 40,
            "hours_worked": 16 * 52,
            "employment_income": 9_152,
            "working_tax_credit_reported": 1,
            "housing_benefit_reported": 1 if claims else 0,
        },
        "ill": {"age": 45, "sda_reported": 1, "war_widows_pension": 5_881.20},
        "older": {"age": 7, "childcare_expenses": 7_800},
        "younger": {"age": 5, "childcare_expenses": 7_800},
    }
    members = list(people)
    simulation = Simulation(
        situation={
            "people": {
                name: {key: {year: value} for key, value in person.items()}
                for name, person in people.items()
            },
            "benunits": {
                "family": {"members": members, "would_claim_uc": {year: False}}
            },
            "households": {
                "home": {
                    "members": members,
                    "region": {year: "LONDON"},
                    "tenure_type": {year: "RENT_FROM_COUNCIL"},
                    "rent": {year: 7_800},
                }
            },
        }
    )
    assert simulation.calculate("disability_premium", year)[0] > 0
    assert (simulation.calculate("housing_benefit", year)[0] > 0) == claims
    assert simulation.calculate("working_tax_credit", year)[0] == pytest.approx(
        credit, abs=0.01
    )


def test_a_reform_to_the_list_or_the_rate():
    path = "gov.dwp.sda.overlapping_benefits"
    person = {"incapacity_benefit": 1_400}
    rate = {"gov.dwp.sda.maximum": {"2026": 200}}
    assert allowance([person], reform=rate) == pytest.approx([9_000], abs=0.01)
    assert allowance([person], reform={path: {"2026": []}}) == pytest.approx(
        [FULL], abs=0.01
    )
    # A list can name a family's benefit.
    simulation = Simulation(
        situation={
            "people": {"p": {"age": {2026: 50}, "sda_reported": {2026: 1}}},
            "benunits": {"b": {"members": ["p"], "child_benefit": {2026: 1_000}}},
            "households": {"h": {"members": ["p"]}},
        },
        reform={path: {"2026": ["child_benefit"]}},
    )
    assert simulation.calculate("sda", 2026)[0] == pytest.approx(5_206.20, abs=0.01)


def test_pensions_overlap_only_after_pension_age():
    # The £1,000 war pension runs all year. Only 7/12 of the balance
    # (£3,036.95) can be displaced from 6 September 2026.
    people = [
        {
            "age": 66,
            "date_of_birth": 19600606,
            "state_pension_reported": pension,
            "war_widows_pension": 1_000,
        }
        for pension in [3_036.94, 3_036.95, 3_036.96, 9_000]
    ]
    assert allowance(people, together=True) == pytest.approx(
        [2_169.26, 2_169.25, 2_169.25, 2_169.25], abs=0.006
    )


def test_scottish_carer_loses_only_paid_sda():
    # SSI 2023/302 reg 16(2): £86.45 less £10 ESA and £10 SDA each week.
    rate = {"gov.dwp.sda.maximum": {"2026": 20}}
    people = [{**CARER, "esa_contrib": 520}] * 4
    assert carer_benefits(people, reform=rate) == pytest.approx(
        [2_935.40, 2_935.40, 3_455.40, 2_935.40], abs=0.01
    )


def test_hospital_premium_for_the_other_partner():
    # As in the £15,367.68 example above, with PIP stopped in hospital.
    stopped = "would_receive_pip_adp_padp_or_scottish_adult_dla_but_for_hospital_stay"
    people = {
        "worker": {
            "age": {2024: 40},
            "hours_worked": {2024: 832},
            "employment_income": {2024: 9_152},
            "working_tax_credit_reported": {2024: 1},
        },
        "patient": {
            "age": {2024: 45},
            stopped: {2024: True},
            "war_widows_pension": {2024: 9_266.40},
        },
        "older": {"age": {2024: 7}, "childcare_expenses": {2024: 7_800}},
        "younger": {"age": {2024: 5}, "childcare_expenses": {2024: 7_800}},
    }
    members = list(people)
    simulation = Simulation(
        situation={
            "people": people,
            "benunits": {
                "family": {
                    "members": members,
                    "would_claim_uc": {2024: False},
                    "would_claim_housing_benefit": {2024: True},
                    "in_specified_or_temporary_accommodation": {2024: True},
                }
            },
            "households": {
                "home": {
                    "members": members,
                    "region": {2024: "LONDON"},
                    "tenure_type": {2024: "RENT_FROM_COUNCIL"},
                    "rent": {2024: 18_000},
                }
            },
        }
    )
    assert simulation.calculate("working_tax_credit", 2024)[0] == pytest.approx(
        15_367.68, abs=0.01
    )
    assert list(
        simulation.calculate("meets_wtc_childcare_partner_exception", 2024)
    ) == [
        False,
        True,
        False,
        False,
    ]
