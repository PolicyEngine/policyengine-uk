"""Student income in Universal Credit and Council Tax Reduction, over drawn
families in the four nations and the councils with their own schemes.

A reference written here from the regulations works out each family's payment
in the twelve assessment periods, from what the model gives the same family
with no student income: the award (UC Regs 2013 reg. 22) less each student's
loan and grant for the period, less £110 (reg. 71), then the benefit cap (reg.
81) and deductions for debts, which leave a penny (SI 2013/380 Sch. 6 para.
3(1)(a)).
"""

import math
from functools import lru_cache

import numpy as np
import pytest

from policyengine_uk import Simulation

FAMILIES = 120
YEARS = [2023, 2026]
PLACES = [
    {"country": "ENGLAND", "region": "LONDON"},
    {"country": "ENGLAND", "region": "NORTH_EAST"},
    {"country": "ENGLAND", "region": "SOUTH_EAST", "local_authority": "OXFORD"},
    {"country": "ENGLAND", "region": "LONDON", "local_authority": "MERTON"},
    {"country": "ENGLAND", "region": "LONDON", "local_authority": "NEWHAM"},
    {"country": "SCOTLAND", "region": "SCOTLAND"},
    {"country": "WALES", "region": "WALES"},
    {"country": "NORTHERN_IRELAND", "region": "NORTHERN_IRELAND"},
]
STUDENT_INPUTS = (
    "student_loan_counted_for_benefits",
    "student_grant_counted_for_benefits",
    "uc_student_income_assessment_periods",
)
# The grant that a Council Tax Reduction scheme counts itself, without an award.
OWN_GRANT = "council_tax_reduction_student_grant"
RESULTS = [
    "uc_unearned_income",
    "uc_income_reduction",
    "universal_credit_pre_benefit_cap",
    "uc_benefit_cap_reduction",
    "uc_benefit_cap_reduction_after_floor",
    "uc_deductions",
    "universal_credit",
    "council_tax_reduction_applicable_income",
    "council_tax_reduction_tax_deduction",
    "council_tax_reduction_working_age_applicable_income",
    "council_tax_reduction_relevant_universal_credit_payments",
    "simulated_council_tax_reduction_benunit",
]


def draw_families(year):
    rng = np.random.default_rng(year)
    families = []
    for number in range(FAMILIES):
        adults = int(rng.integers(1, 3))
        # The model reads two adults 20 or more years apart as parent and child.
        eldest = int(rng.integers(35, 60))
        people = [
            {
                "age": eldest - int(rng.integers(0, 11)),
                "employment_income": float(rng.choice([0, 0, 6_000, 14_000, 27_000])),
                "spousal_maintenance_income": float(rng.choice([0, 0, 2_400.55])),
                "student_loan_counted_for_benefits": float(
                    rng.choice([0, 1_500, 6_000, 9_000.37, 14_000])
                ),
                "student_grant_counted_for_benefits": float(rng.choice([0, 0, 2_600])),
                "uc_student_income_assessment_periods": int(rng.integers(0, 13)),
            }
            for _ in range(adults)
        ]
        if number % 6 == 0:
            people[0]["employment_income_tax_paid"] = 200.0
        people += [{"age": int(rng.integers(0, 15))} for _ in range(rng.integers(0, 4))]
        families.append(
            {
                "people": people,
                "benunit": {
                    "would_claim_uc": True,
                    "claims_all_entitled_benefits": True,
                    "uc_housing_costs_element": float(
                        rng.choice([0, 4_000, 9_000.19, 21_000])
                    ),
                    "uc_deduction_rate": float(rng.choice([0, 0, 0.1, 0.25])),
                },
                "household": {
                    "council_tax": 1_800,
                    "savings": 0,
                    **PLACES[number % len(PLACES)],
                },
            }
        )
    return families


def simulate(families, year, **benunit_inputs):
    """``benunit_inputs`` gives a value for each family."""
    people, benunits, households = {}, {}, {}
    for number, family in enumerate(families):
        members = [f"p{number}_{i}" for i in range(len(family["people"]))]
        for name, person in zip(members, family["people"]):
            people[name] = {key: {year: value} for key, value in person.items()}
        extra = {name: float(values[number]) for name, values in benunit_inputs.items()}
        for groups, key, inputs in (
            (benunits, f"b{number}", {**family["benunit"], **extra}),
            (households, f"h{number}", family["household"]),
        ):
            groups[key] = {
                "members": members,
                **{name: {year: value} for name, value in inputs.items()},
            }
    return Simulation(
        situation={"people": people, "benunits": benunits, "households": households}
    )


def without_students(families, scale=0):
    """The families with each loan and grant multiplied by ``scale``."""
    return [
        {
            **family,
            "people": [
                {
                    name: value * scale
                    if name in (*STUDENT_INPUTS[:2], OWN_GRANT)
                    else value
                    for name, value in person.items()
                }
                for person in family["people"]
            ],
        }
        for family in families
    ]


@lru_cache(maxsize=None)
def results(year, scale, everyone_in=None):
    """``everyone_in`` puts every family in that place (a number in PLACES)."""
    families = without_students(draw_families(year), scale)
    if everyone_in is not None:
        for family in families:
            family["household"] = {**family["household"], **PLACES[everyone_in]}
    sim = simulate(families, year)
    names = [
        *RESULTS,
        "uc_maximum_amount",
        "uc_earned_income",
        "uc_benefit_cap",
        "uc_benefit_cap_welfare_benefits",
        "uc_childcare_element",
        "uc_standard_allowance",
        "benefit_cap_share_of_year_in_operation",
        "forgoes_universal_credit_for_tax_free_childcare",
        "oxford_council_tax_reduction",
        "council_tax_reduction_universal_credit_award",
    ]
    values = {name: np.array(sim.calculate(name, year)) for name in names}
    # Reg. 22 taper for the years in this draw (2015-16 and 2023, 2026).
    values["taper"] = np.full(FAMILIES, 0.65 if year <= 2016 else 0.55)
    return values


@pytest.fixture(scope="module", autouse=True)
def release_results():
    yield
    results.cache_clear()


def to_the_penny(amount):
    """Reg. 6(1): half a penny or more counts as a penny."""
    return math.floor(round(amount * 100, 6) + 0.5) / 100


def uses_monthly_awards(family):
    for person in family["people"]:
        periods = person.get("uc_student_income_assessment_periods", 0)
        amount = sum(
            person.get(key, 0)
            for key in (
                "student_loan_counted_for_benefits",
                "student_grant_counted_for_benefits",
            )
        )
        if periods and to_the_penny(amount / periods) > 110:
            return True
    return False


def monthly_debt(family, plain, i):
    rate = family["benunit"]["uc_deduction_rate"]
    demand = rate * float(plain["uc_standard_allowance"][i]) / 12
    if uses_monthly_awards(family):
        return to_the_penny(round(demand, 4))
    return demand


def reference_payment(family, plain, i):
    """The year's award before the cap and payment, period by period, and the
    child-free part of the reference: nothing is read from the model's
    student income variables."""
    month = {name: float(values[i]) / 12 for name, values in plain.items()}
    award = month["universal_credit_pre_benefit_cap"]
    other = month["uc_benefit_cap_welfare_benefits"] - award
    if uses_monthly_awards(family):
        other = to_the_penny(round(other, 4))
        for name in ("uc_benefit_cap", "uc_childcare_element"):
            if math.isfinite(month[name]):
                month[name] = to_the_penny(round(month[name], 4))
    demand = monthly_debt(family, plain, i)
    capped_share = plain["benefit_cap_share_of_year_in_operation"][i]
    year_award = year_payment = 0
    for paid in awards_in_each_period(family, plain, i):
        year_award += paid
        excess = max(0, other + paid - month["uc_benefit_cap"])
        excess = max(0, excess - month["uc_childcare_element"])
        paid -= min(paid, excess) * capped_share
        year_payment += paid - min(demand, max(0, paid - 0.01))
    return year_award, year_payment


@pytest.mark.parametrize("year", YEARS)
def test_awards_and_payments_follow_the_assessment_periods(year):
    families, plain, student = draw_families(year), results(year, 0), results(year, 1)
    forgoes = "forgoes_universal_credit_for_tax_free_childcare"
    keep = ~(plain[forgoes] | student[forgoes])
    expected = np.array(
        [reference_payment(family, plain, i) for i, family in enumerate(families)]
    )
    award = student["universal_credit_pre_benefit_cap"]
    np.testing.assert_allclose(award[keep], expected[keep, 0], atol=0.02)
    np.testing.assert_allclose(
        student["universal_credit"][keep], expected[keep, 1], atol=0.02
    )
    # The draw reaches every branch.
    lowered = plain["universal_credit_pre_benefit_cap"] - award
    assert ((lowered > 1) & (award > 1)).sum() > 15
    assert ((lowered > 1) & (award == 0)).any()
    assert ((lowered > 1) & (student["uc_deductions"] > 0)).sum() > 5
    assert ((lowered > 1) & (student["uc_benefit_cap_reduction"] > 0)).any()


@pytest.mark.parametrize("year", [2015, 2016])
def test_the_cap_for_part_of_the_year_in_northern_ireland(year):
    """A check of the model's arithmetic. The model starts the cap there on 31 May
    2016, the date of Housing Benefit's cap (SR 2016/55 reg. 1), so it takes its
    share of the year out of each assessment period, and nothing in 2015-16.
    Universal Credit itself came to Northern Ireland later, from 27 September
    2017 (SR 2017/190)."""
    northern_ireland = len(PLACES) - 1
    families = draw_families(year)
    plain, student = (results(year, scale, northern_ireland) for scale in (0, 1))
    expected = np.array(
        [reference_payment(family, plain, i) for i, family in enumerate(families)]
    )
    forgoes = "forgoes_universal_credit_for_tax_free_childcare"
    keep = ~(plain[forgoes] | student[forgoes])
    np.testing.assert_allclose(
        student["universal_credit"][keep], expected[keep, 1], atol=0.02
    )
    award = student["universal_credit_pre_benefit_cap"]
    lowered = plain["universal_credit_pre_benefit_cap"] - award > 1
    capped = lowered & (student["uc_benefit_cap_reduction"] > 0)
    assert capped.any() == (year == 2016)


@pytest.mark.parametrize("year", YEARS)
def test_student_income_never_raises_an_award(year):
    previous = None
    for scale in (0, 0.5, 1, 2):
        now = results(year, scale)
        reduction, maximum = now["uc_income_reduction"], now["uc_maximum_amount"]
        award = now["universal_credit_pre_benefit_cap"]
        assert (reduction >= 0).all() and (reduction <= maximum).all()
        assert (award >= 0).all() and (award <= maximum).all()
        assert (now["universal_credit"] <= award).all()
        if previous is not None:
            assert (award <= previous["universal_credit_pre_benefit_cap"] + 0.01).all()
            before, after = previous["universal_credit"], now["universal_credit"]
            # Only the first switch from annual to monthly rounding can
            # increase a fully capped payment. Check every such pair to
            # the penny, including the number of households affected.
            expected = []
            if scale == 0.5 and year == 2023:
                child_benefit = 52 * (24 + 2 * 15.90)
                expected = [
                    (
                        22020 - child_benefit - 12 * 0.1 * 368.74,
                        12 * (1835 - 241.80 - 36.87),
                    )
                ]
            if year == 2026:
                child_benefit = 52 * (27.05 + 17.90)
                two_children = (22020 - child_benefit, 12 * (1835 - 194.78))
                if scale == 0.5:
                    expected = [(14753, 12 * 1229.42), two_children, two_children]
                elif scale == 1:
                    # A 1,500 loan over 12 periods exceeds the disregard
                    # only at full scale.
                    expected = [two_children]
            rising = after > before + 0.01
            assert (now["uc_benefit_cap_reduction"][rising] > 0).all()
            increases = sorted(
                zip(before[rising].astype(float), after[rising].astype(float))
            )
            np.testing.assert_allclose(increases, expected, atol=0.003, rtol=0)
        previous = now


@pytest.mark.parametrize("year", YEARS)
def test_oxford_keeps_the_reduction_it_gives_with_no_student_income(year):
    plain = results(year, 0)["oxford_council_tax_reduction"]
    assert (plain > 0).any()
    for scale in (0.5, 1, 2):
        np.testing.assert_array_equal(
            results(year, scale)["oxford_council_tax_reduction"], plain
        )


def test_students_change_nothing_for_families_without_student_income():
    year = 2026
    families = draw_families(year)
    mixed = [
        family if number % 2 else plain
        for number, (family, plain) in enumerate(
            zip(families, without_students(families))
        )
    ]
    sim = simulate(mixed, year)
    for name in RESULTS:
        np.testing.assert_array_equal(
            np.array(sim.calculate(name, year))[::2],
            results(year, 0)[name][::2],
            err_msg=name,
        )


@pytest.mark.parametrize(
    "supplied",
    [
        "uc_unearned_income",
        "uc_income_reduction",
        "universal_credit_pre_benefit_cap",
        "universal_credit",
    ],
)
@pytest.mark.parametrize("factor", [0, 0.5, 1])
def test_a_supplied_total_stands_as_supplied(supplied, factor):
    """With a total entered, a loan changes no award, and never makes a family
    without an award count as one with an award."""
    year = 2026
    families, plain = draw_families(year), results(year, 0)
    values = {supplied: plain[supplied] * factor}
    with_loans = simulate(families, year, **values)
    without = simulate(without_students(families), year, **values)
    names = ["universal_credit", "oxford_council_tax_reduction"]
    if supplied != "universal_credit":
        names += [
            "uc_income_reduction",
            "universal_credit_pre_benefit_cap",
            "uc_deductions",
            "uc_benefit_cap_reduction",
            "council_tax_reduction_universal_credit_award",
        ]
    if supplied == "universal_credit_pre_benefit_cap":
        names.remove("uc_income_reduction")
    for name in names:
        np.testing.assert_array_equal(
            with_loans.calculate(name, year),
            without.calculate(name, year),
            err_msg=name,
        )
    assert (
        with_loans.calculate("uc_income_reduction", year)
        <= with_loans.calculate("uc_maximum_amount", year)
    ).all()


def awards_in_each_period(family, plain, i):
    """The award in each of the twelve periods, from the year's award with no
    student income."""
    incomes = []
    for number in range(12):
        income = 0
        for person in family["people"]:
            periods = person.get("uc_student_income_assessment_periods", 0)
            if number < periods:
                amount = (
                    person["student_loan_counted_for_benefits"]
                    + person["student_grant_counted_for_benefits"]
                )
                income += to_the_penny(max(0, amount / periods - 110))
        incomes.append(income)
    annual = float(plain["universal_credit_pre_benefit_cap"][i])
    if not any(incomes) or not annual:
        return [annual / 12] * 12
    maximum = float(plain["uc_maximum_amount"][i]) / 12
    earnings = plain["taper"][i] * float(plain["uc_earned_income"][i]) / 12
    other = float(plain["uc_unearned_income"][i]) / 12
    award = (
        to_the_penny(maximum)
        - to_the_penny(round(earnings, 4))
        - to_the_penny(round(other, 4))
    )
    return [max(0, award - income) for income in incomes]


def test_debts_come_out_of_periods_with_an_award_beside_a_supplied_welfare_total():
    """The total entered fixes the year's benefit cap reduction, which falls on
    the periods in proportion to their awards. Debts take the rate times the
    standard allowance in each period, but leave a penny."""
    year = 2026
    families, plain = draw_families(year), results(year, 0)
    over = np.resize([-5_000.0, 0.0, 1_200.0, 4_000.0, 60_000.0], FAMILIES)
    totals = plain["uc_benefit_cap"]
    totals = np.where(np.isfinite(totals), totals + over, 20_000)
    sim = simulate(families, year, uc_benefit_cap_welfare_benefits=totals)
    result = {name: np.array(sim.calculate(name, year)) for name in RESULTS}
    forgoes = "forgoes_universal_credit_for_tax_free_childcare"
    keep = ~(plain[forgoes] | np.array(sim.calculate(forgoes, year)))
    nine_free = 0
    for i, family in enumerate(families):
        if not keep[i]:
            continue
        awards = awards_in_each_period(family, plain, i)
        if sum(awards) < 0.01:
            assert result["universal_credit"][i] == 0
            continue
        excess = max(0, totals[i] - plain["uc_benefit_cap"][i])
        taken = max(0, excess - plain["uc_childcare_element"][i]) / sum(awards)
        demand = monthly_debt(family, plain, i)
        left = [award * max(0, 1 - taken) for award in awards]
        debts = [min(demand, max(0, paid - 0.01)) for paid in left]
        assert result["uc_deductions"][i] == pytest.approx(sum(debts), abs=0.02)
        assert result["universal_credit"][i] == pytest.approx(
            sum(left) - sum(debts), abs=0.03
        )
        nine_free += demand > 0 and 0 in awards and sum(debts) > 0
    assert nine_free > 3


def test_a_negative_loan_or_grant_is_not_set_against_the_other():
    """12 periods in 2026-27: 2,600 / 12 - 110 = 106.67 to the penny, x 12 =
    1,280.04."""
    amounts = [(-300, 2_600), (2_600, -300), (0, 2_600), (-300, -300)]
    people = {
        f"student_{i}": {
            "age": {2026: 30},
            "student_loan_counted_for_benefits": {2026: loan},
            "student_grant_counted_for_benefits": {2026: grant},
            "uc_student_income_assessment_periods": {2026: 12},
        }
        for i, (loan, grant) in enumerate(amounts)
    }
    simulation = Simulation(situation={"people": people})
    got = simulation.calculate("uc_student_income", 2026)
    np.testing.assert_allclose(got, [1_280.04, 1_280.04, 1_280.04, 0], atol=0.01)


def lone_parent(grant, periods, housing=0):
    """A Scottish lone parent of 35 with a child of 5 and no other income. The
    maximum amount is 424.90 + 303.94 = 728.84 a month in 2026-27."""
    return Simulation(
        situation={
            "people": {
                "parent": {
                    "age": {2026: 35},
                    "student_grant_counted_for_benefits": {2026: grant},
                    "would_claim_scp": {2026: True},
                    "uc_student_income_assessment_periods": {2026: periods},
                },
                "child": {"age": {2026: 5}},
            },
            "benunits": {
                "family": {
                    "members": ["parent", "child"],
                    "would_claim_uc": {2026: True},
                    "claims_all_entitled_benefits": {2026: True},
                    "uc_housing_costs_element": {2026: housing},
                    "uc_deduction_rate": {2026: 0},
                }
            },
            "households": {
                "home": {
                    "members": ["parent", "child"],
                    "country": {2026: "SCOTLAND"},
                    "region": {2026: "SCOTLAND"},
                    "savings": {2026: 0},
                }
            },
        }
    )


@pytest.mark.parametrize(
    "grant, periods, award, child_payment",
    [
        # 838.839166... - 110 = 728.839166..., which rounds to 728.84: no award,
        # so no Scottish Child Payment.
        (10_066.07, 12, 0, 0),
        # 838.834166... - 110 rounds to 728.83 and leaves a penny a month. The
        # Scottish Child Payment is 52 x 28.20.
        (10_066.01, 12, 0.12, 1_466.40),
        # 990.01 / 9 - 110 = 0.001111..., which rounds to nothing.
        (990.01, 9, 8_746.08, 1_466.40),
        # 990.05 / 9 - 110 = 0.005555..., a penny in each of nine periods.
        (990.05, 9, 8_745.99, 1_466.40),
    ],
)
def test_each_period_is_rounded_to_the_penny(grant, periods, award, child_payment):
    """UC Regs 2013 reg. 6(1): half a penny or more counts as a penny."""
    simulation = lone_parent(grant, periods)
    got = simulation.calculate("universal_credit", 2026)[0]
    assert got == pytest.approx(award, abs=0.002)
    paid = simulation.calculate("scottish_child_payment", 2026).sum()
    assert paid == pytest.approx(child_payment, abs=0.01)


def test_a_supplied_payment_without_student_income_keeps_the_pensioner_scheme():
    """A Merton couple of 70 and 60 with an entered Universal Credit payment
    that the model finds no award for. The whole bill, as on main."""
    simulation = Simulation(
        situation={
            "people": {
                "older": {
                    "age": {2026: 70},
                    "state_pension": {2026: 11_000},
                    "employment_income": {2026: 6_000},
                },
                "younger": {"age": {2026: 60}},
            },
            "benunits": {
                "couple": {
                    "members": ["older", "younger"],
                    "is_married": {2026: True},
                    "would_claim_uc": {2026: True},
                    "claims_all_entitled_benefits": {2026: True},
                    "uc_housing_costs_element": {2026: 6_000},
                    "universal_credit": {2026: 1_200},
                }
            },
            "households": {
                "home": {
                    "members": ["older", "younger"],
                    "country": {2026: "ENGLAND"},
                    "region": {2026: "LONDON"},
                    "local_authority": {2026: "MERTON"},
                    "council_tax": {2026: 1_800},
                    "savings": {2026: 0},
                }
            },
        }
    )
    assert simulation.calculate("council_tax_reduction_pensioner", 2026)[0]
    got = simulation.calculate("council_tax_reduction", 2026).sum()
    assert got == pytest.approx(1_800, abs=0.01)


@pytest.mark.parametrize("grant", [0, 990, 2_600])
def test_child_grant_preserves_parents_pensioner_scheme(grant):
    family = {
        "people": [
            {"age": 70, "state_pension": 13_000, "employment_income": 6_000},
            {"age": 60},
            {"age": 17, "student_grant_counted_for_benefits": grant},
        ],
        "benunit": {
            "is_married": True,
            "would_claim_uc": True,
            "claims_all_entitled_benefits": True,
            "uc_housing_costs_element": 0,
            "universal_credit": 1_200,
        },
        "household": {**PLACES[3], "council_tax": 1_800, "savings": 0},
    }
    sim = simulate([family], 2026)
    assert sim.calculate("uc_unearned_income", 2026)[0] == 13_000
    assert sim.calculate("universal_credit", 2026)[0] == 1_200
    assert sim.calculate("council_tax_reduction_pensioner", 2026)[0]
    assert sim.calculate("council_tax_reduction", 2026).sum() == 1_800


@pytest.mark.parametrize(
    "grant, income, award, child_payment",
    [
        (16_384.61, 15_064.56, 0.12, 1_466.40),
        (16_384.62, 15_064.68, 0, 0),
        (16_384.63, 15_064.68, 0, 0),
    ],
)
def test_half_penny_ends_scottish_award(grant, income, award, child_payment):
    # 728.84 + 526.55 = 1,255.39. At the tie, 1,255.385 rounds up.
    sim = lone_parent(grant, 12, housing=6_318.60)
    assert sim.calculate("uc_student_income", 2026)[0] == pytest.approx(
        income, abs=0.002
    )
    assert sim.calculate("universal_credit", 2026)[0] == pytest.approx(award, abs=0.002)
    assert sim.calculate("scottish_child_payment", 2026).sum() == pytest.approx(
        child_payment, abs=0.002
    )


def shared_home(
    grant, country="WALES", age=58, pension_credit=0, claims=True, **student_inputs
):
    people = {
        "owner": {"age": age, "council_tax_benefit_reported": 100},
        "worker": {
            "age": 30,
            "employment_income": 13000,
            "weekly_hours": 20,
            "student_grant_counted_for_benefits": grant,
            "uc_student_income_assessment_periods": 12,
            **student_inputs,
        },
        "child": {"age": 5},
    }
    return Simulation(
        situation={
            "people": {
                name: {k: {2026: v} for k, v in values.items()}
                for name, values in people.items()
            },
            "benunits": {
                "owner_family": {
                    "members": ["owner"],
                    "pension_credit": {2026: pension_credit},
                },
                "worker_family": {
                    "members": ["worker", "child"],
                    "claims_all_entitled_benefits": {2026: claims},
                    "would_claim_uc": {2026: claims},
                    "uc_deduction_rate": {2026: 0},
                    "uc_housing_costs_element": {2026: 0},
                    "child_benefit": {2026: 1406.60},
                },
            },
            "households": {
                "home": {
                    "members": list(people),
                    "country": {2026: country},
                    "region": {2026: "LONDON" if country == "ENGLAND" else country},
                    "council_tax": {2026: 1800},
                    "savings": {2026: 0},
                }
            },
        }
    )


@pytest.mark.parametrize(
    "grant, weekly",
    [
        # WSI 2013/3029 Sch 6 para 5. Earnings and Child Benefit total
        # 14,406.60. The next band starts at 485 x 52 = 25,220.
        (8400, 13.35),
        (10812.40, 13.35),
        (10814.40, 16.80),
    ],
)
def test_welsh_shared_home(grant, weekly):
    sim = shared_home(grant)
    assert sim.calculate("universal_credit", 2026)[1] == 0
    assert sim.calculate("simulated_council_tax_reduction_benunit", 2026)[
        0
    ] == pytest.approx(1800 - 52 * weekly, abs=0.002)


@pytest.mark.parametrize("claims", [True, False])
def test_a_non_dependants_grant_counts_with_and_without_universal_credit(claims):
    """22,806.60 / 52 = 438.59 a week either way. Without the grant the gross
    income of the worker who does not claim is 14,406.60 / 52 = 277.05."""
    for grant, weekly in [(8400, 13.35)] + [(0, 6.70)] * (not claims):
        sim = shared_home(grant, claims=claims)
        assert sim.calculate("council_tax_reduction_non_dep_deductions", 2026)[
            0
        ] == pytest.approx(52 * weekly, abs=0.002)


@pytest.mark.parametrize(
    "country, age, weekly",
    [
        ("SCOTLAND", 58, 10.95),
        ("ENGLAND", 70, 10.60),
        ("WALES", 70, 13.35),
    ],
)
def test_shared_home_national_bands(country, age, weekly):
    # 22,806.60 / 52 = 438.59. The same grant recorded twice counts once.
    sim = shared_home(8400, country, age, education_grants=8400)
    assert sim.calculate("council_tax_reduction_non_dep_deductions", 2026)[
        0
    ] == pytest.approx(52 * weekly, abs=0.002)


@pytest.mark.parametrize(
    "grant, received, weekly",
    [
        (8400, 0, 105.20),
        (0, 0, 46.85),
        (0, 5000, 105.20),
    ],
)
def test_shared_home_housing_benefit(grant, received, weekly):
    # HB reg 74. A deemed loan alone leaves 14,406.60 / 52 below 279.
    # Either receipt takes gross income into the 365 to 485 band.
    sim = shared_home(
        grant,
        student_loans=received,
        student_loan_counted_for_benefits=0 if grant else 8400,
    )
    assert sim.calculate("household_benefits_individual_non_dep_deduction", 2026)[
        1
    ] == pytest.approx(52 * weekly, abs=0.002)


def test_shared_home_pension_credit_recipient():
    # Pension Credit passports the householder. The English pensioner
    # scheme still deducts 10.60 a week for the working non-dependant.
    sim = shared_home(8400, "ENGLAND", 70, pension_credit=2000)
    assert sim.calculate("simulated_council_tax_reduction_benunit", 2026)[
        0
    ] == pytest.approx(1800 - 52 * 10.60, abs=0.002)


def test_scottish_income_thresholds():
    # 728.84 - 550.04 - 100.00 leaves 78.80. Only 78.79 preserves UC.
    # 728.84 - 550.06 - 100.01 - 78.77 exhausts UC exactly.
    families = [
        {
            "people": [
                {
                    "age": 35,
                    "would_claim_scp": True,
                    "student_grant_counted_for_benefits": grant,
                    "uc_student_income_assessment_periods": 12,
                    "spousal_maintenance_income": maintenance,
                },
                {"age": 5},
            ],
            "benunit": {
                "would_claim_uc": True,
                "claims_all_entitled_benefits": True,
                "uc_housing_costs_element": 0,
                "uc_deduction_rate": 0,
                "uc_earned_income": earned,
            },
            "household": {"country": "SCOTLAND", "region": "SCOTLAND", "savings": 0},
        }
        for earned, maintenance, grant in [
            (12000.96, 1200.05, 2265.48),
            (12000.96, 1200.05, 2265.96),
            (12001.20, 1200.06, 2265.24),
        ]
    ]
    sim = simulate(families, 2026)
    np.testing.assert_allclose(
        sim.calculate("universal_credit", 2026), [0.12, 0, 0], atol=0.002
    )
    scp = sim.calculate("scottish_child_payment", 2026).reshape(3, -1).sum(axis=1)
    np.testing.assert_allclose(scp, [1466.40, 0, 0], atol=0.002)


def test_five_percent_in_each_payable_period():
    # 424.90 x 5% = 21.245, rounded before summing. The smaller grant
    # takes 178.89 in nine periods, leaving all twelve payable.
    for grant, periods, before in [(12990, 3, 2186.52), (2600, 12, 7136.07)]:
        sim = lone_parent(grant, 9)
        sim.set_input("uc_deduction_rate", 2026, [0.05])
        debt = 21.25 * periods
        np.testing.assert_allclose(
            sim.calculate("uc_deductions", 2026), [debt], atol=0.002
        )
        np.testing.assert_allclose(
            sim.calculate("universal_credit", 2026), [before - debt], atol=0.002
        )


LOAN, GRANT, PERIODS = STUDENT_INPUTS
# What the schemes count themselves, without an award.
WEEKS = "council_tax_reduction_student_income_weeks"
KIND = "student_loan_counted_for_benefits_type"
FIRST = "uc_student_income_first_assessment_period"
SCOTLAND, WALES, MERTON, NEWHAM = PLACES[5], PLACES[6], PLACES[3], PLACES[4]
KINGSTON = {**MERTON, "local_authority": "KINGSTON_UPON_THAMES"}
WESTMINSTER = {**MERTON, "local_authority": "WESTMINSTER"}


def council_tax_home(place, student, year=2026, **benunit):
    """A lone parent of 35 with a child of 5, no earnings and a bill of 1,800."""
    family = {
        "people": [{"age": 35, **student}, {"age": 5}],
        "benunit": {
            "would_claim_uc": True,
            "claims_all_entitled_benefits": True,
            "uc_housing_costs_element": 0,
            "uc_deduction_rate": 0,
            **benunit,
        },
        "household": {**place, "council_tax": 1_800, "savings": 0},
    }
    return simulate([family], year)


# The applicable amounts for 2026-27 are 10,680.80 in Scotland, 10,917.40 in
# Wales and (95.55 + 87.88) x 52 = 9,538.36 in the councils. Each scheme takes 20%
# of the income above them off 1,800, and Newham 25% off 70% of it, 1,260. The
# income counted is the year's; the reduction is worked out for each week.
ALL_YEAR = {PERIODS: 12, WEEKS: 52}


@pytest.mark.parametrize(
    "place, student, benunit, counted, reduction",
    [
        # SSI 2021/249 reg. 62 step 4: 12 x 110 comes off beside an award of a
        # penny a period, and 52 x 27.50 = 1,430 without one. With the award the
        # child element counts too, up to the penny: 0.12.
        (
            SCOTLAND,
            {GRANT: 16_384.61, PERIODS: 12},
            {"uc_housing_costs_element": 6_318.60},
            15_064.56,
            923.22,
        ),
        (
            SCOTLAND,
            {GRANT: 16_384.62, OWN_GRANT: 16_384.62, PERIODS: 12},
            {"uc_housing_costs_element": 6_318.60},
            14_954.62,
            945.24,
        ),
        # Reg. 59(3): beside a loan a grant counts only for rent or a person
        # that an award covers. There is no award.
        (SCOTLAND, {LOAN: 14_000, GRANT: 1_320, PERIODS: 12}, {}, 12_570, 1_422.16),
        # A payment entered is an award: 13,320 - 1,320, and 3,647.28 of child
        # element.
        (
            SCOTLAND,
            {GRANT: 13_320, PERIODS: 12},
            {"universal_credit": 5_000},
            12_000,
            806.70,
        ),
        # A family that does not claim: 13,320 - 39 x 27.50, then the limit of
        # the disregard. In each of 39 weeks 314.04 is 108.64 above 205.40, and
        # 20% of that is 21.73. The other 13 weeks have no income.
        (
            SCOTLAND,
            {GRANT: 13_320, OWN_GRANT: 13_320},
            {"would_claim_uc": False},
            12_247.50,
            952.62,
        ),
        (SCOTLAND, {OWN_GRANT: 1_072.50}, {"would_claim_uc": False}, 0, 1_800),
        (SCOTLAND, {OWN_GRANT: 1_073.50}, {"would_claim_uc": False}, 1, 1_800),
        # Reg. 61(e): a nursing student's 5,943 for dependants does not count
        # without an award. 10,000 - 1,430 is under the applicable amount.
        (SCOTLAND, {GRANT: 15_943, OWN_GRANT: 10_000, PERIODS: 12}, {}, 8_570, 1_800),
        # The entries don't say how much of the grant is for dependants: the
        # reduction with no student income.
        (SCOTLAND, {GRANT: 15_943, PERIODS: 12}, {}, 0, 1_800),
        # Regs. 59 and 60 name a master's loan and not a doctoral one, with an
        # award or without: 12 x (3,960 / 12 - 110) = 2,640.
        (SCOTLAND, {LOAN: 13_320, KIND: "MASTERS", PERIODS: 12}, {}, 11_890, 1_558.16),
        (SCOTLAND, {LOAN: 13_320, KIND: "DOCTORAL", PERIODS: 12}, {}, 0, 1_800),
        (SCOTLAND, {LOAN: 3_960, KIND: "MASTERS", PERIODS: 12}, {}, 2_640, 1_800),
        (SCOTLAND, {LOAN: 3_960, KIND: "DOCTORAL", PERIODS: 12}, {}, 0, 1_800),
        # WSI 2013/3029 Sch. 11 para. 9: 303 + 390 + 52 x 10 = 1,213 off a loan.
        (WALES, {LOAN: 13_320, **ALL_YEAR}, {}, 12_107, 1_562.08),
        (WALES, {LOAN: 13_320, GRANT: 1_000, **ALL_YEAR}, {}, 13_107, 1_362.08),
        # 12,237 / 39 = 313.77 is 103.82 above 209.95: 20.76 off in 39 weeks.
        (WALES, {LOAN: 13_320, WEEKS: 39}, {"would_claim_uc": False}, 12_237, 990.21),
        # A family that never has an award counts the loan in all of its weeks:
        # 12,627 / 43 - 10 = 283.65 is 73.70 above, and 20% for 43 weeks is
        # 633.83. The year's figure is for the nine periods.
        (
            WALES,
            {LOAN: 13_320, WEEKS: 43},
            {"would_claim_uc": False},
            11_062.395,
            1_166.17,
        ),
        # The weeks are not entered, or the loan is one that Sch. 11 does not
        # name: the reduction with no student income.
        (WALES, {LOAN: 13_320, PERIODS: 12}, {}, 0, 1_800),
        (WALES, {LOAN: 13_320, KIND: "MASTERS", **ALL_YEAR}, {}, 0, 1_800),
        (WALES, {GRANT: 13_320, **ALL_YEAR}, {}, 0, 1_800),
        # Para. 4: 693 off a grant.
        (WALES, {OWN_GRANT: 693, WEEKS: 39}, {"would_claim_uc": False}, 0, 1_800),
        (WALES, {OWN_GRANT: 694, WEEKS: 39}, {"would_claim_uc": False}, 1, 1_800),
        # Sch. 9 para. 40: 15 a week of the allowance leaves 5 of the loan's 10.
        # 1,040 - 780 of the allowance counts as well.
        (
            WALES,
            {LOAN: 13_320, **ALL_YEAR, "widowed_parents_allowance": 1_040},
            {},
            12_367,
            1_458.08,
        ),
        # With an award the student income is in the Secretary of State's figure.
        (WALES, {GRANT: 2_600}, {}, 0, 1_800),
        (NEWHAM, {GRANT: 2_600}, {}, 0, 1_260),
        # The councils' paras 76 and 81 follow the default scheme.
        (MERTON, {LOAN: 13_320, **ALL_YEAR}, {}, 12_107, 1_286.27),
        (KINGSTON, {LOAN: 13_320, **ALL_YEAR}, {}, 12_107, 1_286.27),
        (WESTMINSTER, {LOAN: 13_320, **ALL_YEAR}, {}, 12_107, 1_286.27),
        (NEWHAM, {LOAN: 13_320, **ALL_YEAR}, {}, 12_107, 617.84),
        (NEWHAM, {OWN_GRANT: 13_320, GRANT: 13_320, **ALL_YEAR}, {}, 12_627, 487.84),
        # Amounts below nil, and no period with student income.
        (
            WALES,
            {LOAN: -500, GRANT: 12_320, OWN_GRANT: 12_320, **ALL_YEAR},
            {},
            11_627,
            1_658.08,
        ),
        (SCOTLAND, {GRANT: 13_320, PERIODS: 0}, {}, 0, 1_800),
    ],
)
def test_council_tax_reduction_student_income(
    place, student, benunit, counted, reduction
):
    sim = council_tax_home(place, student, **benunit)
    got = sim.calculate("council_tax_reduction_working_age_student_income", 2026)
    np.testing.assert_allclose(got, [counted, 0], atol=0.002)
    total = sim.calculate("simulated_council_tax_reduction_benunit", 2026)
    np.testing.assert_allclose(total, [reduction], atol=0.01)


@pytest.mark.parametrize(
    "year, student, counted",
    [
        # SSI 2012/303 regs 54 and 59 to March 2022. With an award, reg. 26 adds
        # the award to the income figure, so student income leaves the sum the
        # same, and the model leaves it out.
        (2021, {LOAN: 13_320, **ALL_YEAR}, 12_107),
        (2021, {GRANT: 2_600, PERIODS: 12}, 0),
        # SSI 2021/249 reg. 62 from April 2022.
        (2022, {LOAN: 13_320, PERIODS: 12}, 11_890),
        (2022, {GRANT: 2_600, PERIODS: 12}, 1_280.04),
    ],
)
def test_scottish_student_income_changes_with_the_scheme(year, student, counted):
    sim = council_tax_home(SCOTLAND, student, year)
    got = sim.calculate("council_tax_reduction_working_age_student_income", year)
    np.testing.assert_allclose(got, [counted, 0], atol=0.002)


def test_scotland_before_2022_counts_student_income_only_without_universal_credit():
    """A family that claims would have an award but for the loan, and keeps the
    reduction it has with no loan. One that does not claim counts the 12,107."""
    name = "simulated_council_tax_reduction_benunit"
    loan = {LOAN: 13_320, **ALL_YEAR}
    claims, plain = (
        council_tax_home(SCOTLAND, student, 2021).calculate(name, 2021)
        for student in (loan, {})
    )
    np.testing.assert_allclose(claims, plain, atol=0.001)
    alone = council_tax_home(SCOTLAND, loan, 2021, would_claim_uc=False)
    amount = "council_tax_reduction_working_age_applicable_amount"
    excess = 12_107 - alone.calculate(amount, 2021)
    assert excess > 1_000
    np.testing.assert_allclose(
        alone.calculate(name, 2021), 1_800 - 0.2 * excess, atol=0.01
    )


def with_scheme_entries(families):
    """The families with what the schemes count themselves entered: the whole
    grant, over 52 / 12 weeks for each period."""
    for family in families:
        for person in family["people"]:
            if PERIODS in person:
                person[OWN_GRANT] = person[GRANT]
                person[WEEKS] = person[PERIODS] * 52 / 12
    return families


def own_scheme_student_income(person, awards, place):
    """One student's income under the scheme's own rules for the year."""
    loan, grant, periods = (person.get(name, 0) for name in STUDENT_INPUTS)
    if not periods or not (loan or grant):
        return 0
    if place == SCOTLAND:
        without = max(0, (loan or grant) / periods - 27.50 * 52 / 12)
        with_award = max(0, to_the_penny((loan + grant) / periods) - 110)
        return sum(with_award if award else without for award in awards[:periods])
    if any(awards):
        return 0
    if loan:
        return max(0, loan - 693 - 10 * 52 * periods / 12) + grant
    return max(0, grant - 693)


@pytest.mark.parametrize("place", [3, 4, 5, 6])
@pytest.mark.parametrize("year", YEARS)
def test_council_tax_student_income_over_drawn_families(year, place):
    families, plain = draw_families(year), results(year, 0, place)
    for family in with_scheme_entries(families):
        family["household"] = {**family["household"], **PLACES[place]}
    sim = simulate(families, year)
    name = "council_tax_reduction_working_age_student_income"
    got = iter(np.array(sim.calculate(name, year)))
    forgoes = sim.calculate("forgoes_universal_credit_for_tax_free_childcare", year)
    kinds = set()
    for i, family in enumerate(families):
        awards = [round(a, 2) for a in awards_in_each_period(family, plain, i)]
        if forgoes[i]:
            awards = [0] * 12
        for person in family["people"]:
            want = own_scheme_student_income(person, awards, PLACES[place])
            assert next(got) == pytest.approx(want, abs=0.02), (i, person)
            if want:
                kinds.add((any(awards), 0 in awards))
    # Scotland reaches awards in all, some and no periods.
    assert len(kinds) == (3 if PLACES[place] == SCOTLAND else 1)


@pytest.mark.parametrize(
    "place, year, pay, ages, students, reduction",
    [
        # Wales: (9,090 - 693) / 39 - 10 = 205.31 a week is under the applicable
        # amount of 209.95, so nothing comes off in the nine periods without an
        # award. In the other three the income is the award, the maximum amount.
        (WALES, 2026, 0, [5], [{LOAN: 9_090, WEEKS: 39}], 1_800),
        # (13,500 - 693) / 39 - 10 = 318.38 is 20.55 above 297.83. 20% of it for
        # 39 weeks is 160.33.
        (WALES, 2026, 0, [5, 8], [{LOAN: 13_500, WEEKS: 39}], 1_639.67),
        # Over 43 weeks, September to June, 12,807 / 43 - 10 = 287.84 is under it.
        (WALES, 2026, 0, [5, 8], [{LOAN: 13_500, WEEKS: 43}], 1_800),
        # A final year of 35 weeks: 355.91 is 58.08 above, for 35 weeks.
        (WALES, 2026, 0, [5, 8], [{LOAN: 13_500, WEEKS: 35}], 1_393.41),
        # With no weeks entered it could be any of these: as with no loan.
        (WALES, 2026, 0, [5, 8], [{LOAN: 13_500}], 1_800),
        # 2023-24: 205.31 is 18.60 above 90.40 + 77.78 + 18.53 = 186.71. 20% for
        # 39 weeks is 145.06.
        (WALES, 2023, 0, [5], [{LOAN: 9_090, WEEKS: 39}], 1_654.94),
        # Scotland: without student income 7,700 of pay after the disregard and
        # 3,647.28 of child element are 666.48 above 10,680.80, and the year's
        # reduction is 1,666.70. In the four periods with the grant, 9,090 / 4 less
        # 27.50 a week leaves no award and no reduction. 8 / 12 x 1,666.70.
        (
            SCOTLAND,
            2026,
            9_000,
            [5],
            [{GRANT: 9_090, OWN_GRANT: 9_090, PERIODS: 4}],
            1_111.14,
        ),
        # The same grant over the whole year leaves an award of 59.34 a period:
        # 7,700 + 7,770 + 712.08 is 5,501.28 above. The year's sum is right here.
        (SCOTLAND, 2026, 9_000, [5], [{GRANT: 9_090, PERIODS: 12}], 699.74),
        # The councils: 205.31 is 21.88 above 95.55 + 87.88 = 183.43. 20% for 39
        # weeks is 170.65, and Newham's 25% is 213.31, off 1,260.
        (MERTON, 2026, 0, [5], [{LOAN: 9_090, WEEKS: 39}], 1_629.35),
        (KINGSTON, 2026, 0, [5], [{LOAN: 9_090, WEEKS: 39}], 1_629.35),
        (WESTMINSTER, 2026, 0, [5], [{LOAN: 9_090, WEEKS: 39}], 1_629.35),
        (NEWHAM, 2026, 0, [5], [{LOAN: 9_090, WEEKS: 39}], 1_046.69),
        # 8,397 / 43 - 10 = 185.28 is 1.85 above. The nine periods without an
        # award are 39 of the 43 weeks: 14.42.
        (MERTON, 2026, 0, [5], [{LOAN: 9_090, WEEKS: 43}], 1_785.58),
        # A Welsh couple who both study. In five periods the loans, 900 and 890,
        # end the award of 970.91. They count 215.31 + 198.78 - 20 = 394.09 a
        # week, 126.14 above 159.85 + 87.88 + 20.22 = 267.95. 20% for 65 / 3 weeks
        # is 546.62. In four periods the 900 leaves an award, and three have no
        # student income.
        (
            WALES,
            2026,
            0,
            [5],
            [
                {LOAN: 9_090, WEEKS: 39},
                {LOAN: 5_000, PERIODS: 5, WEEKS: 65 / 3},
            ],
            1_253.38,
        ),
    ],
)
def test_reduction_follows_the_weeks_of_the_year(
    place, year, pay, ages, students, reduction
):
    adults = [{"age": 35, **student} for student in students]
    adults[0]["employment_income"] = pay
    family = {
        "people": adults + [{"age": age} for age in ages],
        "benunit": {
            "is_married": len(adults) == 2,
            "would_claim_uc": True,
            "claims_all_entitled_benefits": True,
            "uc_housing_costs_element": 0,
            "uc_deduction_rate": 0,
        },
        "household": {**place, "council_tax": 1_800, "savings": 0},
    }
    sim = simulate([family], year)
    total = sim.calculate("simulated_council_tax_reduction_benunit", year)
    np.testing.assert_allclose(total, [reduction], atol=0.01)
    if "local_authority" in place:
        council = place["local_authority"].lower() + "_council_tax_reduction"
        np.testing.assert_array_equal(sim.calculate(council, year), total)


def by_period(person, place):
    """One student's income in each of their periods: Universal Credit's
    figure, and the scheme's own for a period without an award."""
    loan, grant, periods = (person.get(name, 0) for name in STUDENT_INPUTS)
    if not periods or not (loan or grant):
        return 0, 0
    weeks = 52 / 12
    if place == SCOTLAND:
        own = max(0, (loan or grant) / periods - 27.50 * weeks)
    elif loan:
        own = max(0, (loan - 693) / periods - 10 * weeks) + grant / periods
    else:
        own = max(0, grant - 693) / periods
    return max(0, to_the_penny((loan + grant) / periods) - 110), own


@pytest.mark.parametrize("year", [2023, 2026, 2029])
def test_reduction_is_the_average_of_the_periods_over_drawn_families(year):
    """The year's reduction, added up here period by period from what the
    model gives the same families with no student income: with their claims,
    for the periods with an award, and with no claim, for the others."""
    places = [SCOTLAND, WALES, MERTON, NEWHAM, KINGSTON, WESTMINSTER]
    families = draw_families(year)
    for number, family in enumerate(families):
        family["household"] = {
            "council_tax": 1_800,
            "savings": 0,
            **places[number % len(places)],
        }
        family["people"][0]["council_tax_benefit_reported"] = 100
        for person in family["people"]:
            if PERIODS in person:
                drawn = person[PERIODS]
                person[PERIODS] = 4 if drawn < 5 else 9 if drawn < 11 else 12
        # The rates of a debt say nothing about the award.
        family["benunit"]["uc_deduction_rate"] = 0
    with_scheme_entries(families)
    alone = [
        {
            **family,
            "benunit": {
                **family["benunit"],
                "would_claim_uc": False,
                "claims_all_entitled_benefits": False,
            },
        }
        for family in without_students(families)
    ]
    student, plain, unclaimed = (
        simulate(group, year) for group in (families, without_students(families), alone)
    )

    def read(sim, name):
        return np.array(sim.calculate(name, year, map_to="benunit"), float)

    ctr = "simulated_council_tax_reduction_benunit"
    got, before = read(student, ctr), read(plain, ctr)
    base = "council_tax_reduction_working_age_applicable_"
    local = "council_tax_reduction_applicable_"
    uc = {
        name: read(plain, name)
        for name in (
            "uc_maximum_amount",
            "uc_earned_income",
            "uc_unearned_income",
            "uc_earned_income_before_work_allowance",
            "uc_child_element",
            "council_tax_reduction_relevant_universal_credit_payments",
            base + "income",
        )
    }
    own = {
        name: read(unclaimed, name)
        for name in (
            base + "income",
            base + "amount",
            local + "income",
            local + "amount",
        )
    }
    choice = "forgoes_universal_credit_for_tax_free_childcare"
    keep = (read(plain, "uc_benefit_cap_reduction") == 0) & ~(
        plain.calculate(choice, year) | student.calculate(choice, year)
    )
    councils = student.tax_benefit_system.parameters(f"{year}-04-30").gov
    checked = set()
    for i, family in enumerate(families):
        if not keep[i]:
            continue
        place = places[i % len(places)]
        scheme = councils.local_authorities[
            place.get("local_authority", place["country"]).lower()
        ].council_tax_reduction
        month = {name: values[i] / 12 for name, values in uc.items()}
        award_before = (
            to_the_penny(month["uc_maximum_amount"])
            - to_the_penny(round(0.55 * month["uc_earned_income"], 4))
            - to_the_penny(round(month["uc_unearned_income"], 4))
        )
        prefix = base if place in (SCOTLAND, WALES) else local
        incomes = [by_period(person, place) for person in family["people"]]
        periods = [person.get(PERIODS, 0) for person in family["people"]]
        want, kinds = 0, set()
        for number in range(12):
            counted, own_rules = (
                sum(x[rule] for x, n in zip(incomes, periods) if n > number)
                for rule in (0, 1)
            )
            award = max(0, award_before - counted)
            if award < 0.005:
                income = own[prefix + "income"][i] / 12 + own_rules
                amount = own[prefix + "amount"][i] / 12
            elif place == SCOTLAND:
                payments = "council_tax_reduction_relevant_universal_credit_payments"
                income = month[base + "income"] - month[payments] + counted
                income += min(month["uc_child_element"], award)
                amount = own[prefix + "amount"][i] / 12
            else:
                income = month["uc_earned_income_before_work_allowance"] + award
                income += month["uc_unearned_income"] + counted
                amount = month["uc_maximum_amount"]
            excess = max(0, income - amount) * scheme.means_test.withdrawal_rate
            want += max(0, 150 * scheme.maximum_support_rate - excess)
            kinds.add((counted > 0, award > 0))
        assert got[i] == pytest.approx(want, abs=0.05), (i, family, before[i])
        if abs(got[i] - before[i]) > 1:
            checked |= {(i % len(places), len(kinds))}
    # Each scheme has a family whose reduction moves in part of the year.
    assert {place for place, kinds in checked if kinds > 1} == set(range(len(places)))


@pytest.mark.parametrize(
    "place, student, benunit",
    [
        # An amount entered for the year does not say what each period had.
        (WALES, {LOAN: 9_090, WEEKS: 39}, {"universal_credit": 2_186.52}),
        (
            WALES,
            {LOAN: 9_090, WEEKS: 39},
            {"universal_credit_pre_benefit_cap": 2_186.52},
        ),
        (MERTON, {LOAN: 13_500, WEEKS: 39}, {"uc_income_reduction": 6_559.56}),
        (SCOTLAND, {LOAN: 13_500}, {"uc_unearned_income": 6_559.56}),
        # The weeks of a loan or grant, or the grant that the scheme counts.
        (WALES, {LOAN: 20_000}, {}),
        (NEWHAM, {LOAN: 20_000, PERIODS: 12}, {}),
        (WESTMINSTER, {GRANT: 20_000, WEEKS: 43}, {}),
        (SCOTLAND, {GRANT: 20_000}, {}),
        # A loan that the scheme does not name.
        (KINGSTON, {LOAN: 20_000, WEEKS: 39, KIND: "MASTERS"}, {}),
        # Universal Credit's figure alone.
        (MERTON, {"uc_student_income": 15_000, WEEKS: 39}, {}),
    ],
)
@pytest.mark.parametrize("pay", [0, 9_000])
def test_reduction_ignores_student_income_the_entries_do_not_settle(
    place, student, benunit, pay
):
    """The reduction is then the one with no student income."""
    got, without = (
        council_tax_home(
            place, {"employment_income": pay, **inputs}, **benunit
        ).calculate("simulated_council_tax_reduction_benunit", 2026)
        for inputs in (student, {})
    )
    np.testing.assert_allclose(got, without, atol=0.001)


@pytest.mark.parametrize("payment", [0, 3_000])
def test_an_entered_payment_is_an_award_that_student_income_did_not_end(payment):
    """A Merton couple of 70 and 60 with a loan that would use up the award in
    every period. With a payment entered they have one, so neither Council Tax
    Reduction nor Housing Benefit treats them as pensioners."""
    family = {
        "people": [
            {"age": 70, "state_pension": 5_000},
            {"age": 60, "employment_income": 6_000, LOAN: 20_000, PERIODS: 12},
        ],
        "benunit": {
            "is_married": True,
            "would_claim_uc": True,
            "claims_all_entitled_benefits": True,
            "uc_housing_costs_element": 6_000,
            "universal_credit": payment,
        },
        "household": {**MERTON, "council_tax": 1_800, "savings": 0},
    }
    sim = simulate([family], 2026)
    assert sim.calculate("is_uc_entitled", 2026)[0] == (payment > 0)
    for name in (
        "council_tax_reduction_pensioner",
        "housing_benefit_pension_age_regulations_apply",
    ):
        assert sim.calculate(name, 2026)[0] == (payment == 0), name


@pytest.mark.parametrize(
    "first, award, whole_bill",
    [
        # 970.91 a period without student income. Each loan, 1,160 - 110, uses it
        # up. The periods are the same four, eight, or six across the year's end.
        (1, 8 * 970.91, False),
        (5, 4 * 970.91, True),
        (11, 6 * 970.91, False),
    ],
)
def test_partners_periods_can_begin_apart(first, award, whole_bill):
    """One loan, 3,947 x 3 / 52 - 10 = 217.71 a week, is under a Merton couple's
    applicable amount. Two are over it, so the reduction is less than the bill
    where they count together."""
    loan = {LOAN: 4_640, PERIODS: 4, WEEKS: 52 / 3}
    family = {
        "people": [{"age": 35, **loan}, {"age": 35, **loan, FIRST: first}, {"age": 5}],
        "benunit": {
            "is_married": True,
            "would_claim_uc": True,
            "claims_all_entitled_benefits": True,
            "uc_housing_costs_element": 0,
            "uc_deduction_rate": 0,
        },
        "household": {**MERTON, "council_tax": 1_800, "savings": 0},
    }
    sim = simulate([family], 2026)
    paid = sim.calculate("universal_credit", 2026)
    np.testing.assert_allclose(paid, [award], atol=0.01)
    total = sim.calculate("simulated_council_tax_reduction_benunit", 2026)[0]
    assert (abs(total - 1_800) < 0.01) == whole_bill
    assert total > 1_000


def test_one_home_does_not_change_the_reduction_of_another():
    """Homes whose student income counts in different periods, and homes with
    none, get together what each gets alone, to the bit."""
    students = [
        {LOAN: 13_500, WEEKS: 39},
        {GRANT: 9_090, OWN_GRANT: 9_090, PERIODS: 4, WEEKS: 15},
        {},
        {LOAN: 13_320, PERIODS: 12},
    ]
    homes = [
        {
            "people": [{"age": 35, "employment_income": 9_000, **student}, {"age": 5}],
            "benunit": {
                "would_claim_uc": True,
                "claims_all_entitled_benefits": True,
                "uc_housing_costs_element": 0,
                "uc_deduction_rate": 0,
            },
            "household": {**place, "council_tax": 1_800, "savings": 0},
        }
        for place in (SCOTLAND, WALES, NEWHAM)
        for student in students
    ]
    names = ["simulated_council_tax_reduction_benunit", "newham_council_tax_reduction"]
    together = simulate(homes, 2026)
    alone = [simulate([home], 2026) for home in homes]
    for name in names:
        np.testing.assert_array_equal(
            together.calculate(name, 2026),
            np.concatenate([sim.calculate(name, 2026) for sim in alone]),
        )


def test_a_mixed_age_couple_are_pensioners_only_in_the_periods_without_an_award():
    """SI 2012/2885 reg. 3. A Merton couple of 70 and 60 with a loan over nine
    periods that ends their award in those: 9 / 12 of the pension-age scheme's
    1,800, which does not count the loan, and 3 / 12 of Merton's own 1,260."""
    family = {
        "people": [
            {"age": 70, "state_pension": 5_000},
            {"age": 60, "employment_income": 6_000, LOAN: 20_000},
        ],
        "benunit": {
            "is_married": True,
            "would_claim_uc": True,
            "claims_all_entitled_benefits": True,
            "uc_housing_costs_element": 6_000,
            "uc_deduction_rate": 0,
        },
        "household": {**MERTON, "council_tax": 1_800, "savings": 0},
    }
    sim = simulate([family], 2026)
    got = sim.calculate("simulated_council_tax_reduction_benunit", 2026)
    np.testing.assert_allclose(got, [1_665], atol=0.01)
    own = sim.calculate("merton_council_tax_reduction", 2026)
    np.testing.assert_allclose(own, [315], atol=0.01)


def test_the_choice_of_tax_free_childcare_is_made_for_the_whole_year():
    """A loan over four periods leaves an award worth more than Tax-Free
    Childcare. The same loan in every period would not, but that is no reason
    to assess those four periods as if the family had made the other choice."""

    def home(loan, periods, **benunit):
        family = {
            "people": [
                {"age": 35, "employment_income": 20_000, "weekly_hours": 35}
                | {LOAN: loan, PERIODS: periods},
                {"age": 2, "childcare_expenses": 8_000},
            ],
            "benunit": {
                "would_claim_uc": True,
                "claims_all_entitled_benefits": True,
                "uc_housing_costs_element": 0,
                "uc_deduction_rate": 0,
                **benunit,
            },
            "household": {**MERTON, "council_tax": 1_800, "savings": 0},
        }
        return simulate([family], 2026)

    choice = "forgoes_universal_credit_for_tax_free_childcare"
    sim = home(3_640, 4)
    assert not sim.calculate(choice, 2026)[0]
    assert home(10_920, 12).calculate(choice, 2026)[0]
    name = "simulated_council_tax_reduction_benunit"
    fixed = home(3_640, 4, **{choice: False})
    np.testing.assert_array_equal(
        sim.calculate(name, 2026), fixed.calculate(name, 2026)
    )


@pytest.mark.parametrize(
    "place, student, weekly",
    [
        # 13,000 of pay is 250 a week, and 8,400 more makes 411.54. The next
        # band starts at 279, and in Newham at 316 after 183.
        (MERTON, {}, 5.20),
        (MERTON, {GRANT: 8_400}, 10.60),
        # Money for less than half of the year leaves the band as it is.
        (MERTON, {GRANT: 8_400, PERIODS: 6}, 10.60),
        (MERTON, {GRANT: 8_400, PERIODS: 5}, 5.20),
        (WESTMINSTER, {GRANT: 8_400}, 10.60),
        (KINGSTON, {GRANT: 8_400}, 11.50),
        (NEWHAM, {}, 14.96),
        (NEWHAM, {GRANT: 8_400}, 22.61),
        # Only the part of a loan that is received counts.
        (MERTON, {LOAN: 8_400}, 5.20),
        (MERTON, {LOAN: 8_400, "student_loans": 8_400}, 10.60),
        # Oxford's scheme sets its bands by earnings (para. 43).
        (PLACES[2], {GRANT: 8_400}, 5.20),
    ],
)
def test_councils_count_a_non_dependants_grant(place, student, weekly):
    """Para. 30(2) and (9) of the councils' schemes."""
    people = {
        "owner": {"age": 58, "council_tax_benefit_reported": 100},
        "worker": {"age": 30, "employment_income": 13_000, "weekly_hours": 20}
        | student,
    }
    sim = Simulation(
        situation={
            "people": {
                name: {key: {2026: value} for key, value in person.items()}
                for name, person in people.items()
            },
            "benunits": {name: {"members": [name]} for name in people},
            "households": {
                "home": {
                    "members": list(people),
                    "council_tax": {2026: 1_800},
                    "savings": {2026: 0},
                    **{key: {2026: value} for key, value in place.items()},
                }
            },
        }
    )
    name = (
        place["local_authority"].lower() + "_council_tax_reduction_non_dep_deductions"
    )
    assert sim.calculate(name, 2026)[0] == pytest.approx(52 * weekly, abs=0.01)
