"""Property-based tests for the Housing Benefit passport through Income Support,
income-based JSA and income-related ESA.

SI 2006/213 Sch 5 para 4 and Sch 6 para 5 (NI: SR 2006/405 Sch 6 para 4 and
Sch 7 para 5) disregard the whole of the income and capital of a claimant on
income support, an income-based jobseeker's allowance or an income-related
employment and support allowance. The maximum is the eligible rent, capped
at the LHA rate for LHA tenants, less non-dependant deductions (regs 70 and
74). Reg 75 and SI 2006/214 reg 56 set a 50p weekly payment minimum.
Reg 5(1)(b) applies the working-age regulations to a claimant over State
Pension Credit age whose partner is on one of these benefits, so the
passport has no age condition.

Invariants, for any generated population of renting families with a
continuing award (some with a non-dependant in the household):

1. Receipt: in_receipt_of_income_support_jsa_ib_or_esa_ir is true exactly when
   Income Support, income-based JSA or income-related ESA is positive.
2. Passport: a family in receipt has nil applicable income, assessable
   capital and tariff income, and meets the capital limit.
3. Maximum: every family's entitlement is at most the payable maximum
   (rent, capped at the LHA rate for LHA tenants, less non-dependant
   deductions). Set awards whose weekly amount rounds below 50p to zero.
   A family in receipt gets exactly the payable maximum.
4. Metamorphic: for a family in receipt, raising its earnings, pensions and
   savings changes neither its entitlement nor its eligibility.
5. Metamorphic: adding a positive Income Support, income-based JSA or
   income-related ESA amount never lowers Housing Benefit before the benefit
   cap. (After the cap it can: those benefits count towards the cap. That is
   an intended difference, so the test reads the pre-cap amount.)
6. Ages: social tenants in receipt with no non-dependants get the rent if it
   reaches the weekly minimum and zero below it, whether their members are
   of working age, a mixed-age couple or over State Pension age.
7. Contributory JSA and ESA are not a passport: moving an amount from
   income-based to contribution-based JSA or ESA turns the passport off, and
   with no guarantee credit either (which passports a pension-age family in
   its own right) the family's savings stay its capital.
"""

from decimal import Decimal, ROUND_HALF_UP

import numpy as np
import pytest
from hypothesis import HealthCheck, example, given, settings
from hypothesis import strategies as st

from policyengine_uk import Simulation
from policyengine_uk.model_api import WEEKS_IN_YEAR

YEAR = 2025
PROPERTY_SETTINGS = settings(
    max_examples=5,
    deadline=None,
    derandomize=True,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.data_too_large],
)
# State Pension age is 66 until 2026-27 finishes phasing up; 67 and over is
# unambiguously pension age and 60 and under unambiguously working age.
PENSION_AGE = st.integers(67, 90)
WORKING_AGE = st.integers(18, 60)
SHAPES = {
    "single_working": ([WORKING_AGE], 0),
    "couple_working": ([WORKING_AGE, WORKING_AGE], 0),
    "lone_parent": ([WORKING_AGE], 2),
    "couple_with_children": ([WORKING_AGE, WORKING_AGE], 1),
    "mixed_age": ([PENSION_AGE, WORKING_AGE], 0),
    "single_pension": ([PENSION_AGE], 0),
}
RENTING_TENURES = ["RENT_FROM_COUNCIL", "RENT_FROM_HA", "RENT_PRIVATELY"]
SOCIAL_TENURES = ["RENT_FROM_COUNCIL", "RENT_FROM_HA"]
BENEFITS = ["income_support", "jsa_income", "esa_income"]
money = st.floats(0, 20_000, allow_nan=False, allow_infinity=False)
weekly_penny_rents = st.integers(0, 20_000 * 100 // WEEKS_IN_YEAR).map(
    lambda pence: pence * WEEKS_IN_YEAR / 100
)
award = st.one_of(st.just(0.0), st.floats(1, 12_000, allow_nan=False))
MINIMUM_RENTS = [
    dict(
        adults=[
            dict(
                age=age,
                employment_income=0.0,
                private_pension_income=0.0,
                state_pension=0.0,
            )
            for age in (40, 35)
        ],
        children=[],
        tenure="RENT_FROM_COUNCIL",
        rent=pence * WEEKS_IN_YEAR / 100,
        savings=0.0,
        awards=dict(income_support=1.0, jsa_income=0.0, esa_income=0.0),
        non_dependant_earnings=None,
    )
    for pence in (49, 50, 51)
]

# The first rent is LHA-capped. The others straddle 49.5p per week after
# the lowest 2025–26 deduction, £19.65 per week (£1,021.80 annually).
PRIVATE_FRACTIONAL_RENTS = [
    MINIMUM_RENTS[0]
    | {"tenure": "RENT_PRIVATELY", "rent": rent, "non_dependant_earnings": 20_000}
    for rent in (19_999.1234, 1_047.5394, 1_047.61234)
]


@st.composite
def families(
    draw, tenures=RENTING_TENURES, non_dependants=True, shapes=None, rents=money
):
    shape = draw(st.sampled_from(sorted(shapes or SHAPES)))
    ages, n_children = SHAPES[shape]
    return dict(
        shape=shape,
        adults=[
            dict(
                age=draw(age),
                employment_income=draw(st.one_of(st.just(0.0), money)),
                private_pension_income=draw(st.one_of(st.just(0.0), money)),
                state_pension=draw(money),
            )
            for age in ages
        ],
        children=[draw(st.integers(0, 15)) for _ in range(n_children)],
        tenure=draw(st.sampled_from(tenures)),
        rent=draw(rents),
        savings=draw(st.one_of(st.just(0.0), st.floats(0, 40_000))),
        awards={benefit: draw(award) for benefit in BENEFITS},
        non_dependant_earnings=(
            draw(st.one_of(st.none(), st.floats(0, 40_000))) if non_dependants else None
        ),
    )


def situation(units, bump=0.0, awards=None, ages=None, year=YEAR):
    """Build a simulation with one claimant benefit unit per family, first in
    each household, followed by any non-dependant's own benefit unit.

    bump raises every adult's earnings and pensions and the savings; awards
    overrides each family's benefit amounts; ages overrides adult ages.
    """
    people, benunits, households = {}, {}, {}
    for i, unit in enumerate(units):
        members = []
        for j, adult in enumerate(unit["adults"]):
            name = f"a{i}_{j}"
            age = adult["age"] if ages is None else ages[i][j]
            person = {
                "age": {year: age},
                # The drawn adults are the claimant and partner, however far
                # apart their ages; the age presumption alone would read a
                # partner 20 or more years younger as the claimant's child.
                "is_claimant_or_partner": {year: True},
                "employment_income": {year: adult["employment_income"] + bump},
                "private_pension_income": {
                    year: adult["private_pension_income"] + bump
                },
            }
            if age >= 67:
                person["state_pension_reported"] = {year: adult["state_pension"]}
            if j == 0:
                person["housing_benefit_reported"] = {year: 1.0}
            people[name] = person
            members.append(name)
        for k, child_age in enumerate(unit["children"]):
            name = f"c{i}_{k}"
            people[name] = {
                "age": {year: child_age},
                "is_claimant_or_partner": {year: False},
            }
            members.append(name)
        family_awards = unit["awards"] if awards is None else awards[i]
        benunits[f"b{i}"] = {
            "members": list(members),
            "would_claim_uc": {year: False},
            **{benefit: {year: family_awards[benefit]} for benefit in BENEFITS},
        }
        household_members = list(members)
        if unit["non_dependant_earnings"] is not None:
            name = f"n{i}"
            people[name] = {
                "age": {year: 30},
                # The claimant of their own benefit unit.
                "is_claimant_or_partner": {year: True},
                "employment_income": {year: unit["non_dependant_earnings"]},
            }
            benunits[f"nb{i}"] = {"members": [name], "would_claim_uc": {year: False}}
            household_members.append(name)
        households[f"h{i}"] = {
            "members": household_members,
            "tenure_type": {year: unit["tenure"]},
            "rent": {year: unit["rent"]},
            "savings": {year: unit["savings"] + bump},
        }
    return {"people": people, "benunits": benunits, "households": households}


VARIABLES = [
    "in_receipt_of_income_support_jsa_ib_or_esa_ir",
    "income_support",
    "jsa_income",
    "esa_income",
    "housing_benefit_applicable_income",
    "housing_benefit_assessable_capital",
    "housing_benefit_tariff_income",
    "housing_benefit_entitlement",
    "housing_benefit_eligible",
    "housing_benefit_pre_benefit_cap",
    "housing_benefit_non_dep_deductions",
    "benunit_contains_household_head",
    "LHA_eligible",
    "housing_benefit_LHA_rate",
]


def calculate(units, **kwargs):
    sim = Simulation(situation=situation(units, **kwargs))
    values = {v: np.asarray(sim.calculate(v, YEAR)) for v in VARIABLES}
    benunit_ids = list(sim.populations["benunit"].ids)
    claimants = [benunit_ids.index(f"b{i}") for i in range(len(units))]
    values = {k: v[claimants] for k, v in values.items()}
    capital = sim.tax_benefit_system.parameters(
        YEAR
    ).gov.dwp.housing_benefit.means_test.capital
    values["capital_limit"] = min(capital.working_age.limit, capital.pension_age.limit)
    return values


def weekly_pence(annual_amount):
    """Recover weekly amounts already stated in whole pence before annualising."""
    return np.rint(np.asarray(annual_amount, dtype=float) * 100 / WEEKS_IN_YEAR).astype(
        int
    )


def payable_annual_amount(weekly_award_pence):
    # A whole-penny weekly award rounds to itself and cannot tie at 49.5p.
    return (
        np.where(weekly_award_pence >= 50, weekly_award_pence, 0) * WEEKS_IN_YEAR / 100
    )


def payable_stored_amount(annual_amount):
    weekly = annual_amount.astype(float) * 100 / WEEKS_IN_YEAR
    stored_halfway = np.float32(49.5 * WEEKS_IN_YEAR / 100)
    weekly = np.where(annual_amount == stored_halfway, 49.5, weekly)
    return np.where(np.floor(weekly + 0.5) >= 50, annual_amount, 0)


def _annual_award_at_weekly_minimum(annual_award):
    weekly = (annual_award / WEEKS_IN_YEAR).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )
    return annual_award if weekly >= Decimal("0.50") else Decimal(0)


def maximum_housing_benefit(units, values):
    # These households have a sole rent payer. When the other adult is
    # the household head, the passport claimant has no rent liability.
    rent = np.where(
        values["benunit_contains_household_head"],
        [unit["rent"] for unit in units],
        0,
    )
    lha = values["LHA_eligible"]
    lha_rate = values["housing_benefit_LHA_rate"]
    deductions = values["housing_benefit_non_dep_deductions"]

    # Keep the exact whole-weekly-penny oracle where all terms lie on
    # that grid. Statutory LHA rates and full non-dependant rates do.
    rent_pence = weekly_pence(rent)
    lha_pence = weekly_pence(lha_rate)
    capped_rent_pence = np.where(lha, np.minimum(rent_pence, lha_pence), rent_pence)
    whole_penny_maximum = payable_annual_amount(
        capped_rent_pence - weekly_pence(deductions)
    )

    # For fractional rents, calculate the unwithdrawn maximum in the
    # model's storage precision before applying the weekly rounding rule.
    stored_rent = rent.astype(np.float32)
    capped_rent = np.where(lha, np.minimum(stored_rent, lha_rate), stored_rent)
    return np.where(
        rent == rent_pence * WEEKS_IN_YEAR / 100,
        whole_penny_maximum,
        payable_stored_amount(capped_rent - deductions),
    )


def receipt(values):
    return values["in_receipt_of_income_support_jsa_ib_or_esa_ir"].astype(bool)


@PROPERTY_SETTINGS
@example(units=MINIMUM_RENTS)
@example(units=PRIVATE_FRACTIONAL_RENTS)
@given(
    st.lists(
        families(rents=st.one_of(weekly_penny_rents, money)),
        min_size=1,
        max_size=20,
    )
)
def test_receipt_passport_and_maximum(units):
    assert_receipt_passport_and_maximum(units)


def assert_receipt_passport_and_maximum(units):
    values = calculate(units)
    on_benefit = receipt(values)
    amounts = np.stack([values[benefit] for benefit in BENEFITS])
    # 1. Receipt.
    assert np.array_equal(on_benefit, (amounts > 0).any(axis=0))
    # 2. Passport.
    for variable in [
        "housing_benefit_applicable_income",
        "housing_benefit_assessable_capital",
        "housing_benefit_tariff_income",
    ]:
        assert np.all(values[variable][on_benefit] == 0), variable
    assert np.all(
        values["housing_benefit_assessable_capital"][on_benefit]
        <= values["capital_limit"]
    )
    # 3. Payable maximum.
    maximum = maximum_housing_benefit(units, values)
    entitlement = values["housing_benefit_entitlement"]
    assert np.all(entitlement <= maximum + 0.01)
    assert np.allclose(entitlement[on_benefit], maximum[on_benefit], atol=0.01)

    return values


def test_passport_maximum_with_weekly_penny_rents():
    test_receipt_passport_and_maximum.hypothesis.inner_test(units=MINIMUM_RENTS)


def test_passport_maximum_with_fractional_private_rents():
    values = assert_receipt_passport_and_maximum(PRIVATE_FRACTIONAL_RENTS)
    assert receipt(values).all()
    assert values["LHA_eligible"].all()
    lha = values["housing_benefit_LHA_rate"]
    assert 0 < lha[0] < PRIVATE_FRACTIONAL_RENTS[0]["rent"]
    assert all(lha[i] > PRIVATE_FRACTIONAL_RENTS[i]["rent"] for i in (1, 2))
    np.testing.assert_array_equal(
        values["housing_benefit_non_dep_deductions"], np.float32(19.65 * 52)
    )
    entitlement = values["housing_benefit_entitlement"]
    assert entitlement[1] == 0
    np.testing.assert_allclose(entitlement[2], 25.81234, rtol=0, atol=0.0001)


@pytest.mark.parametrize(
    ("rent_pence", "deduction_pence", "excess_income", "expected"),
    [
        # Deducting 983p weekly leaves 49p, 50p and 51p respectively.
        pytest.param(1_032, 983, 0, 0, id="49p-after-deduction"),
        pytest.param(1_033, 983, 0, 50 * WEEKS_IN_YEAR / 100, id="50p-after-deduction"),
        pytest.param(1_034, 983, 0, 51 * WEEKS_IN_YEAR / 100, id="51p-after-deduction"),
        # The 65% taper on 128p of annual excess income cuts 51p by 1.6p
        # a week. The taper on 112p cuts it by 1.4p a week.
        pytest.param(51, 0, 1.28, 0, id="49.4p-after-taper"),
        pytest.param(51, 0, 1.12, 496 * WEEKS_IN_YEAR / 1_000, id="49.6p-after-taper"),
        # Annual excess income of 80.04p cuts 51p by 1.0005p a week.
        pytest.param(
            51,
            0,
            0.8004,
            499_995 * WEEKS_IN_YEAR / 1_000_000,
            id="49.9995p-after-taper",
        ),
    ],
)
def test_payment_minimum_after_deductions_and_taper(
    rent_pence, deduction_pence, excess_income, expected
):
    unit = {**MINIMUM_RENTS[0], "rent": rent_pence * WEEKS_IN_YEAR / 100}
    if excess_income:
        unit["awards"] = dict.fromkeys(BENEFITS, 0.0)
    inputs = situation([unit])
    inputs["benunits"]["b0"].update(
        housing_benefit_non_dep_deductions={
            YEAR: deduction_pence * WEEKS_IN_YEAR / 100
        },
        housing_benefit_applicable_amount={YEAR: 0.0},
        housing_benefit_applicable_income={YEAR: excess_income},
    )
    sim = Simulation(situation=inputs)
    entitlement = sim.calculate("housing_benefit_entitlement", YEAR)[0]
    if excess_income == 0 or expected == 0:
        # The exact 50p weekly case pays £26. The old float32 subtraction
        # of the rent and deduction paid £25.999969482421875 instead.
        assert entitlement == np.float32(expected)
    else:
        np.testing.assert_allclose(entitlement, expected, rtol=0, atol=0.0001)
        assert 0 < entitlement < 26


@pytest.mark.parametrize("isolated", [False, True], ids=["mixed", "isolated"])
def test_payment_minimum_after_actual_non_dependant_deduction(isolated):
    # The sole rent payer is passported and their non-dependant has £250
    # weekly gross earnings from 17 hours of work. The deduction is £45.15
    # weekly. Breakfast only costs £4.35 weekly for the claimant.
    deduction = Decimal("45.15") * WEEKS_IN_YEAR
    cases = [
        (Decimal(rent) + meals, meals)
        for meals in (Decimal(0), Decimal("4.35") * WEEKS_IN_YEAR)
        for rent in ("2373.53", "2373.54", "2373.55")
    ]
    if isolated:
        cases = cases[1:2]
    units = [
        MINIMUM_RENTS[0]
        | {
            "adults": MINIMUM_RENTS[0]["adults"][:1],
            "rent": float(rent),
            "non_dependant_earnings": 250 * WEEKS_IN_YEAR,
        }
        for rent, _ in cases
    ]
    inputs = situation(units)
    for i, (_, meals) in enumerate(cases):
        inputs["people"][f"n{i}"]["weekly_hours"] = {YEAR: 17}
        if meals:
            inputs["benunits"][f"b{i}"]["meals_included_in_rent"] = {
                YEAR: "BREAKFAST_ONLY"
            }
    sim = Simulation(situation=inputs)
    ids = list(sim.populations["benunit"].ids)
    claimants = [ids.index(f"b{i}") for i in range(len(cases))]
    np.testing.assert_array_equal(
        sim.calculate("housing_benefit_on_passporting_benefit", YEAR)[claimants],
        True,
    )
    np.testing.assert_array_equal(
        sim.calculate("housing_benefit_non_dep_deductions", YEAR)[claimants],
        np.float32(float(deduction)),
    )
    np.testing.assert_array_equal(
        sim.calculate("housing_benefit_meals_deduction", YEAR)[claimants],
        [np.float32(float(meals)) for _, meals in cases],
    )
    expected = [
        np.float32(float(_annual_award_at_weekly_minimum(rent - meals - deduction)))
        for rent, meals in cases
    ]
    np.testing.assert_array_equal(
        sim.calculate("housing_benefit_entitlement", YEAR)[claimants],
        expected,
    )


def test_payment_minimum_includes_exact_weekly_half_penny():
    half_penny_rent = 25.74  # £0.495 a week over 52 weeks.
    previous_rent = np.nextafter(np.float32(half_penny_rent), np.float32(0)).item()
    rents = [25.688, previous_rent, half_penny_rent, 25.792]
    units = [{**MINIMUM_RENTS[0], "rent": rent} for rent in rents]
    sim = Simulation(situation=situation(units))
    stored_rents = sim.calculate("benunit_rent", YEAR)
    np.testing.assert_array_equal(stored_rents, np.asarray(rents, dtype=np.float32))
    assert not sim.calculate("LHA_eligible", YEAR).any()
    assert not sim.calculate("housing_benefit_meals_deduction", YEAR).any()
    assert not sim.calculate("housing_benefit_non_dep_deductions", YEAR).any()
    assert not sim.calculate("housing_benefit_applicable_income", YEAR).any()

    # The earlier representable rent still falls below 49.5p a week.
    # Pay the unrounded stored rent at and above the halfway point.
    expected = [0, 0, stored_rents[2], stored_rents[3]]
    np.testing.assert_array_equal(
        sim.calculate("housing_benefit_entitlement", YEAR), expected
    )


def test_payment_minimum_on_fractional_penny_rent():
    # £25.995 annually is about 49.99p a week and rounds to 50p for payability.
    sim = Simulation(situation=situation([{**MINIMUM_RENTS[0], "rent": 25.995}]))
    entitlement = sim.calculate("housing_benefit_entitlement", YEAR)[0]
    np.testing.assert_allclose(entitlement, 25.995, rtol=0, atol=0.00001)


@pytest.mark.parametrize(
    ("year", "rent_pence", "count", "earnings", "deduction_pence", "tolerance"),
    [
        pytest.param(2025, 13_595, 3, 250, 4_515, 0.001, id="three-deductions"),
        pytest.param(2026, 143_870, 12, 500, 11_985, 0.016, id="twelve-deductions"),
    ],
)
def test_payment_minimum_after_calculated_deductions(
    year, rent_pence, count, earnings, deduction_pence, tolerance
):
    # In 2025–26 £250 weekly attracts £45.15, and in 2026–27 £500 weekly
    # attracts £119.85. Each deduction falls wholly on the sole rent payer.
    unit = {**MINIMUM_RENTS[0], "rent": rent_pence * WEEKS_IN_YEAR / 100}
    inputs = situation([unit], year=year)
    for k in range(count):
        name = f"n0_{k}"
        inputs["people"][name] = {
            "age": {year: 30},
            "is_claimant_or_partner": {year: True},
            "employment_income": {year: earnings * WEEKS_IN_YEAR},
            "weekly_hours": {year: 17},
        }
        inputs["benunits"][f"nb0_{k}"] = {
            "members": [name],
            "would_claim_uc": {year: False},
        }
        inputs["households"]["h0"]["members"].append(name)
    sim = Simulation(situation=inputs)
    total_deduction_pence = count * deduction_pence
    np.testing.assert_allclose(
        sim.calculate("housing_benefit_non_dep_deductions", year)[0],
        total_deduction_pence * WEEKS_IN_YEAR / 100,
        rtol=0,
        atol=tolerance,
    )
    entitlement = sim.calculate("housing_benefit_entitlement", year)[0]
    assert entitlement > 0
    # The annual deduction sums and rents cannot all be represented exactly
    # in float32. Allow about two storage steps at the operands' scales.
    np.testing.assert_allclose(
        entitlement,
        (rent_pence - total_deduction_pence) * WEEKS_IN_YEAR / 100,
        rtol=0,
        atol=tolerance,
    )


@pytest.mark.parametrize("board_and_attendance", [False, True], ids=["rent", "board"])
def test_payment_minimum_after_calculated_applicable_income(board_and_attendance):
    # In annual pence, 1,638,572 - 1,155,752 = 482,820 applicable income.
    # The single claimant's 2025–26 allowance is 478,660p (9,205p weekly).
    # The taper takes 65% of the 4,160p excess, leaving 2,600p from 5,304p rent.
    unit = {
        **MINIMUM_RENTS[0],
        "adults": MINIMUM_RENTS[0]["adults"][:1],
        "rent": 56_420 / 100 if board_and_attendance else 5_304 / 100,
        "tenure": "RENT_PRIVATELY" if board_and_attendance else "RENT_FROM_COUNCIL",
        "awards": dict.fromkeys(BENEFITS, 0.0),
    }
    inputs = situation([unit])
    inputs["people"]["a0_0"]["spousal_maintenance_income"] = {YEAR: 1_638_572 / 100}
    benunit = inputs["benunits"]["b0"]
    benunit["housing_benefit_applicable_income_childcare_element"] = {
        YEAR: 1_155_752 / 100
    }
    if board_and_attendance:
        # The rent officer route deducts 51,116p for meals from 56,420p.
        # A nil LHA rate distinguishes this route from the ordinary LHA cap.
        benunit.update(
            housing_benefit_board_and_attendance_determination={YEAR: True},
            housing_benefit_meals_deduction={YEAR: 51_116 / 100},
            housing_benefit_LHA_rate={YEAR: 0.0},
        )
    sim = Simulation(situation=inputs)
    if board_and_attendance:
        assert sim.calculate("LHA_eligible", YEAR)[0]
        np.testing.assert_allclose(
            sim.calculate("LHA_cap", YEAR)[0], 5_304 / 100, rtol=0, atol=0.0001
        )
    np.testing.assert_allclose(
        sim.calculate("housing_benefit_applicable_amount", YEAR)[0],
        9_205 * WEEKS_IN_YEAR / 100,
        rtol=0,
        atol=0.001,
    )
    np.testing.assert_allclose(
        sim.calculate("housing_benefit_applicable_income", YEAR)[0],
        482_820 / 100,
        rtol=0,
        atol=0.002,
    )
    np.testing.assert_array_equal(
        sim.calculate("housing_benefit_entitlement", YEAR),
        np.float32(26),
    )


@PROPERTY_SETTINGS
@given(
    st.lists(families(), min_size=1, max_size=20),
    st.floats(1, 50_000, allow_nan=False),
)
def test_passported_entitlement_ignores_income_and_capital(units, bump):
    before = calculate(units)
    after = calculate(units, bump=bump)
    on_benefit = receipt(before)
    assert np.array_equal(on_benefit, receipt(after))
    for variable in ["housing_benefit_entitlement", "housing_benefit_eligible"]:
        assert np.allclose(
            before[variable][on_benefit], after[variable][on_benefit], atol=0.01
        ), variable


@PROPERTY_SETTINGS
@given(
    st.lists(families(), min_size=1, max_size=20),
    st.sampled_from(BENEFITS),
    st.floats(1, 12_000, allow_nan=False),
)
def test_receipt_never_lowers_pre_cap_housing_benefit(units, benefit, amount):
    without = [{b: 0.0 for b in BENEFITS} for _ in units]
    with_benefit = [{**w, benefit: amount} for w in without]
    off = calculate(units, awards=without)
    on = calculate(units, awards=with_benefit)
    assert not receipt(off).any()
    assert receipt(on).all()
    assert np.all(
        on["housing_benefit_pre_benefit_cap"]
        >= off["housing_benefit_pre_benefit_cap"] - 0.01
    )
    assert np.all(on["housing_benefit_eligible"] >= off["housing_benefit_eligible"])


@PROPERTY_SETTINGS
@example(units=MINIMUM_RENTS, benefit="income_support", amount=1.0)
@given(
    st.lists(
        families(
            tenures=SOCIAL_TENURES,
            non_dependants=False,
            shapes=["couple_working", "mixed_age"],
            # Exactly representable rents give a determinate expectation
            # even beside the 49.5p threshold.
            rents=st.floats(0, 20_000, allow_nan=False, width=32),
        ),
        min_size=1,
        max_size=20,
    ),
    st.sampled_from(BENEFITS),
    st.floats(1, 12_000, allow_nan=False),
)
def test_passported_social_tenant_gets_the_rent_at_any_age(units, benefit, amount):
    awards = [{**{b: 0.0 for b in BENEFITS}, benefit: amount} for _ in units]
    rents = np.array([unit["rent"] for unit in units], dtype=np.float32)
    payable_rents = payable_stored_amount(rents)
    for first, second in [(40, 35), (70, 35), (70, 68)]:
        ages = [[first, second] for _ in units]
        values = calculate(units, awards=awards, ages=ages)
        assert receipt(values).all()
        assert values["housing_benefit_eligible"].all()
        assert np.allclose(
            values["housing_benefit_entitlement"], payable_rents, atol=0.01
        )


@PROPERTY_SETTINGS
@given(
    st.lists(families(non_dependants=False), min_size=1, max_size=20),
    st.floats(1, 12_000, allow_nan=False),
)
def test_contributory_jsa_and_esa_are_not_a_passport(units, amount):
    no_awards = [{b: 0.0 for b in BENEFITS} for _ in units]
    contributory = situation(units, awards=no_awards)
    for name, person in contributory["people"].items():
        # The first adult of each family is its claimant.
        if name.startswith("a") and name.endswith("_0"):
            person["jsa_contrib"] = {YEAR: amount}
            person["esa_contrib"] = {YEAR: amount}
    # A pension-age family can still have its capital disregarded through the
    # Guarantee Credit passport, so hold that at nil to isolate this one.
    for name, benunit in contributory["benunits"].items():
        if name.startswith("b"):
            benunit["guarantee_credit"] = {YEAR: 0.0}
    sim = Simulation(situation=contributory)
    on_benefit = np.asarray(
        sim.calculate("in_receipt_of_income_support_jsa_ib_or_esa_ir", YEAR)
    )
    assert not on_benefit.any()
    capital = np.asarray(sim.calculate("housing_benefit_assessable_capital", YEAR))
    savings = np.array([unit["savings"] for unit in units])
    # With neither passport the family's savings count as its capital (no
    # non-dependants here, so no household apportionment).
    assert np.allclose(capital, savings, atol=0.01)


@pytest.mark.parametrize(
    ("year", "routes"),
    [
        pytest.param(2026, ["pension"], id="segmented-pension-alone"),
        pytest.param(2026, ["pension", "passport", "rebuilt"], id="segmented-mixed"),
        pytest.param(2025, ["pension", "passport", "rebuilt"], id="annual-mixed"),
    ],
)
def test_payment_minimum_for_unwithdrawn_maximum(year, routes):
    tie = np.float32(25.74)
    rents = np.array(
        [np.nextafter(tie, np.float32(0)), tie, np.nextafter(tie, np.float32(np.inf))]
    )
    units = [
        {
            **MINIMUM_RENTS[0],
            "rent": float(rent),
            "adults": [
                {
                    **MINIMUM_RENTS[0]["adults"][0],
                    "age": 70 if route == "pension" else 40,
                }
            ],
            "awards": {
                **dict.fromkeys(BENEFITS, 0.0),
                "income_support": float(route == "passport"),
            },
        }
        for route in routes
        for rent in rents
    ]
    inputs = situation(units, year=year)
    for benunit in inputs["benunits"].values():
        benunit["guarantee_credit"] = {year: 0}
    sim = Simulation(situation=inputs)
    income = sim.calculate("housing_benefit_applicable_income", year)
    stored_rent = sim.calculate("benunit_rent", year)
    assert income.dtype == stored_rent.dtype == np.float32
    np.testing.assert_array_equal(stored_rent, np.tile(rents, len(routes)))
    np.testing.assert_array_equal(income, 0)
    np.testing.assert_array_equal(
        sim.calculate("housing_benefit_non_dep_deductions", year), 0
    )
    np.testing.assert_array_equal(
        sim.calculate("housing_benefit_meals_deduction", year), 0
    )
    np.testing.assert_array_equal(sim.calculate("LHA_eligible", year), False)
    np.testing.assert_array_equal(
        sim.calculate("housing_benefit_pension_age_regulations_apply", year),
        np.repeat([route == "pension" for route in routes], len(rents)),
    )
    np.testing.assert_array_equal(
        sim.calculate("housing_benefit_on_passporting_benefit", year),
        np.repeat([route == "passport" for route in routes], len(rents)),
    )

    expected = np.tile([np.float32(0), tie, rents[2]], len(routes))
    for benunit in inputs["benunits"].values():
        benunit["housing_benefit_applicable_income"] = {year: 0}
    override = Simulation(situation=inputs)
    np.testing.assert_array_equal(
        override.calculate("housing_benefit_entitlement", year), expected
    )
    np.testing.assert_array_equal(
        sim.calculate("housing_benefit_entitlement", year), expected
    )


def test_social_passport_at_stored_payment_boundary():
    tie = np.float32(25.74)
    rents = [
        np.nextafter(tie, np.float32(0)),
        tie,
        np.nextafter(tie, np.float32(np.inf)),
    ]
    units = [{**MINIMUM_RENTS[0], "rent": float(rent)} for rent in rents]
    test_passported_social_tenant_gets_the_rent_at_any_age.hypothesis.inner_test(
        units=units, benefit="income_support", amount=1.0
    )


@pytest.mark.parametrize(
    "population", ["single-pension", "pension-only", "alongside-rebuilt"]
)
@pytest.mark.parametrize(
    "supply_income", [False, True], ids=["retained", "annual-override"]
)
def test_payment_minimum_for_positive_pension_taper(population, supply_income):
    year = 2026
    # At 65% the exact annual residuals are £25.7395, £25.74 and £26.
    # The first is below 49.5p weekly, the second ties, and the third
    # pays £26 on either route. The former native annual override paid
    # £26.00006103515625 after rounding the taper before subtraction.
    rents = [5_351.04, 26.39, 1_001]
    pensions = [8_192.77, 1, 1_500]
    expected_award = [
        _annual_award_at_weekly_minimum(
            Decimal(str(rent)) - Decimal("0.65") * Decimal(str(pension))
        )
        for rent, pension in zip(rents, pensions)
    ]
    if population == "single-pension":
        rents, pensions, expected_award = rents[:1], pensions[:1], expected_award[:1]
    mixed = population == "alongside-rebuilt"
    units = [
        {
            **MINIMUM_RENTS[0],
            "rent": rent,
            "adults": [
                {
                    **MINIMUM_RENTS[0]["adults"][0],
                    "age": 70,
                    "private_pension_income": pension,
                }
            ],
            "awards": dict.fromkeys(BENEFITS, 0.0),
        }
        for rent, pension in zip(rents, pensions)
    ]
    expected_income = list(pensions)
    if mixed:
        # £1,000 of wages plus £505 other income. The standard £260
        # disregard leaves income of £1,245 earlier. The later
        # accommodation disregard leaves £505 against a £500 allowance.
        rebuilt = units[0] | {
            "rent": 29,
            "adults": [
                {
                    **MINIMUM_RENTS[0]["adults"][0],
                    "employment_income": 1_000,
                    "private_pension_income": 505,
                }
            ],
        }
        units.append(rebuilt)
        expected_income.append((1_245 * 182 + 505 * 183) / 365)
        # Supplying annual income applies to the whole population. The
        # equivalent annual amount exhausts this working-age row's rent.
        expected_award.append(0 if supply_income else Decimal("25.75") * 183 / 365)

    inputs = situation(units, year=year)
    for i, benunit in enumerate(inputs["benunits"].values()):
        rebuilt_row = i == len(pensions)
        benunit.update(
            guarantee_credit={year: 0},
            savings_credit={year: 0},
            housing_benefit_applicable_amount={year: 500 if rebuilt_row else 0},
            in_specified_or_temporary_accommodation={year: rebuilt_row},
        )
        if supply_income:
            benunit["housing_benefit_applicable_income"] = {year: expected_income[i]}
    sim = Simulation(situation=inputs)
    np.testing.assert_array_equal(
        sim.calculate("housing_benefit_pension_age_regulations_apply", year),
        [True] * len(pensions) + [False] * mixed,
    )
    np.testing.assert_array_equal(
        sim.calculate("housing_benefit_applicable_income", year),
        np.float32(expected_income),
    )
    np.testing.assert_array_equal(
        sim.calculate("housing_benefit_entitlement", year),
        np.float32(expected_award),
    )


def test_payment_minimum_after_actual_wages_and_raw_childcare_expenses():
    year = 2026
    # £10,000 wages have no income tax or NI. After the £1,300 standard
    # and £889.20 additional disregards, expenses of £2,840.92 and
    # £2,841.08 leave excesses of £1.28 and £1.12 over £4,968.60.
    # £26.52 less the 65% taper is £25.688 and £25.792 (49.4p and 49.6p).
    unit = {
        **MINIMUM_RENTS[0],
        "adults": [{**MINIMUM_RENTS[0]["adults"][0], "employment_income": 10_000}],
        "children": [8],
        "rent": 26.52,
        "awards": dict.fromkeys(BENEFITS, 0.0),
    }
    expenses = [2_840.92, 2_841.08]
    inputs = situation([unit, unit], year=year)
    for i, expense in enumerate(expenses):
        inputs["people"][f"a{i}_0"].update(
            weekly_hours={year: 16}, childcare_expenses={year: expense}
        )
    sim = Simulation(situation=inputs)
    np.testing.assert_array_equal(
        sim.calculate("housing_benefit_net_earnings", year), 10_000
    )
    np.testing.assert_array_equal(
        sim.calculate("num_relevant_children_for_housing_benefit_childcare", year), 1
    )
    for variable, expected in {
        "housing_benefit_applicable_income_childcare_element": expenses,
        "housing_benefit_applicable_income_disregard": [2_189.20, 2_189.20],
        "housing_benefit_applicable_amount": [4_968.60, 4_968.60],
        "housing_benefit_applicable_income": [4_969.88, 4_969.72],
        "housing_benefit_entitlement": [0, 25.792],
    }.items():
        actual = sim.calculate(variable, year)
        np.testing.assert_allclose(
            actual, expected, atol=0.001, rtol=0, err_msg=variable
        )
    assert sim.calculate("housing_benefit_entitlement", year)[0] == 0
