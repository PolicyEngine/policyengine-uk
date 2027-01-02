"""Property-based tests for income derived from capital in the legacy means tests.

Income Support, Housing Benefit, Pension Credit and council tax reduction
treat rent, interest and dividends as capital, not income (IS Regs 1987 reg
48(4) and Sch 9 para 22; HB Regs 2006 reg 46(4) and Sch 5 para 17; HB (SPC)
Regs 2006 Sch 5 para 22; SPC Regs 2002 Sch IV para 18), and disregard tax only
on income they take into account. Rent for letting part of the home stays
income, less £20 a week per occupier.

Invariants, for any generated population of families:

1. Invariance: where nobody in the population has employed earnings or
   self-employment income, scaling property, savings interest and dividend
   income (by 0 and 3) changes none of the four means-test incomes, and none
   of Income Support, Housing Benefit, Pension Credit or council tax
   reduction. Universal Credit and tax credits, which have their own income
   rules, are held fixed. Incomes are kept within the basic rate band, where
   extra income from capital cannot change the tax on other income through
   the personal allowance taper or the High Income Child Benefit Charge.
   Marriage Allowance is held at nil: whether a spouse can transfer it
   depends on their income including income from capital, which is a
   legitimate way for income from capital to change the tax on counted
   income.
   Intended exception: earnings carry the extra tax they cause, including on
   savings, dividends and rent, in all four tests. With
   earnings, income from capital can move that tax: earnings under the
   personal allowance can leave rent or dividends taxable. Where someone has
   earnings, each means-test income changes by exactly minus the change in
   the tax that test deducts (legacy_means_test_deducted_income_tax, summed
   over the members it counts; for council tax reduction,
   council_tax_reduction_tax_deduction, which applies each scheme's own
   rule) and in its earnings disregard, which never exceeds net earnings,
   unless a floor binds or the family takes a route that does not use the
   test's own income rules. The test compares the awards wherever none of
   those taxes or disregards moves.
2. Bounds: the counted home-letting income is between nil and the rent, and
   equals the rent less £20 a week, floored at nil.
3. Monotone: more rent from part of the home never lowers a means-test income
   and never raises Income Support, Housing Benefit, Pension Credit or council
   tax reduction.
4. Tax: legacy_means_test_income_tax, the Step 4 split the tests read
   without earnings, is between nil and both income tax and the tax on
   counted income before reductions (earned_income_tax), and equals income
   tax when there is no savings, dividend or property income and no Step 7
   charge. The tax each test deducts (legacy_means_test_deducted_income_tax)
   is between nil and the income tax before the winter fuel payment charge;
   it equals that tax when nobody has savings, dividend or property income
   and no Step 7 charge applies; and without earnings it equals
   legacy_means_test_income_tax, except where the nil floor on the tax on
   uncounted income binds. Within the basic rate band it is never below
   legacy_means_test_income_tax: earnings never lower the tax on income from
   capital there. Each test floors the sum of the deduction over the members
   it counts at nil.
5. Tariff: the council tax reduction tariff income that replaces the actual
   income from capital is never negative, never more than the Universal
   Credit yield at the 16,000 capital limit (40 steps of 250 at 4.35 a month,
   2,088 a year), which exceeds the uncapped Scottish pensioner tariff on the
   generated savings of up to 20,000 (20 steps of 500 at 1 a week, 1,040), nil
   outside the national schemes (Northern Ireland, and English people under
   pension age, whose local schemes set their own), and never falls when
   savings rise while the family stays on the same route (pensioner, UC
   award, passport, guarantee credit, savings credit only).
6. Differential: for every generated family without self-employment income,
   Income Support and Housing Benefit deduct, for each person they count, the
   same income tax as Pension Credit's tax line: the pre-charge income tax
   less legacy_means_test_uncounted_income_tax_without_earnings. The council
   tax reduction line deducts council_tax_reduction_tax_deduction, which
   deducts that tax only in the schemes it leaves to the legacy means tests
   (the English and Welsh working-age schemes and outside Great Britain).
   In Scotland's working-age scheme and Great Britain's pensioner schemes it
   applies those schemes' own rules
   (test_council_tax_reduction_tax_deduction_properties.py), so there the
   line does not read Pension Credit's tax.
7. Applicant: where the household head does not apply alone for council tax
   reduction, council_tax_reduction_home_letting_income equals
   legacy_benefits_home_letting_income; where the head applies alone, her
   council tax reduction income moves with her own rent from letting part of
   the home and not with anyone else's.
"""

from itertools import combinations

import numpy as np
import pytest
from hypothesis import HealthCheck, example, given, settings
from hypothesis import strategies as st
from policyengine_core.simulations import SimulationBuilder

from policyengine_uk import CountryTaxBenefitSystem, Simulation

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")

PROPERTY_SETTINGS = settings(
    max_examples=8,
    deadline=None,
    derandomize=True,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.data_too_large],
)
YEARS = [2025, 2026]
REGIONS = ["NORTH_EAST", "LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]
TENURES = ["RENT_FROM_COUNCIL", "RENT_PRIVATELY", "OWNED_OUTRIGHT"]
PENSION_AGE = st.integers(67, 95)
WORKING_AGE = st.integers(18, 60)
SHAPES = {
    "single_pension": [("adult", PENSION_AGE)],
    "couple_pension": [("adult", PENSION_AGE), ("adult", PENSION_AGE)],
    "single_working": [("adult", WORKING_AGE)],
    "couple_working": [("adult", WORKING_AGE), ("adult", WORKING_AGE)],
    "lone_parent": [("adult", WORKING_AGE), ("child", st.integers(0, 5))],
}
MEANS_TEST_INCOMES = [
    "income_support_applicable_income",
    "housing_benefit_applicable_income",
    "pension_credit_income",
    "council_tax_reduction_applicable_income",
]
AWARDS = ["income_support", "housing_benefit", "pension_credit", "council_tax_benefit"]
# Each adult's earnings plus pensions stay below £22,000 and each income from
# capital below £2,000, so even at three times the capital income an adult's
# income stays inside the basic rate band.
small = st.floats(0, 2_000, allow_nan=False, allow_infinity=False)


@st.composite
def adults(draw, age):
    return dict(
        age=age,
        employment_income=draw(st.one_of(st.just(0.0), st.floats(0, 12_000))),
        state_pension=draw(st.floats(0, 10_000)) if age >= 67 else 0.0,
        private_pension_income=draw(st.one_of(st.just(0.0), st.floats(0, 2_000))),
        property_income=draw(st.one_of(st.just(0.0), small)),
        savings_interest_income=draw(st.one_of(st.just(0.0), small)),
        dividend_income=draw(st.one_of(st.just(0.0), small)),
        sublet_income=draw(st.one_of(st.just(0.0), st.floats(0, 8_000))),
    )


@st.composite
def families(draw):
    shape = draw(st.sampled_from(sorted(SHAPES)))
    members = []
    for role, age in SHAPES[shape]:
        a = draw(age)
        members.append((role, draw(adults(a)) if role == "adult" else dict(age=a)))
    return dict(
        shape=shape,
        members=members,
        region=draw(st.sampled_from(REGIONS)),
        tenure=draw(st.sampled_from(TENURES)),
        rent=draw(st.floats(0, 15_000)),
        savings=draw(st.one_of(st.just(0.0), st.floats(0, 20_000))),
        reported=draw(st.booleans()),
        universal_credit=draw(st.sampled_from([0.0, 3_000.0])),
    )


populations = st.lists(families(), min_size=1, max_size=4)
ZERO_INCOME = dict(
    employment_income=0.0,
    state_pension=0.0,
    private_pension_income=0.0,
    property_income=0.0,
    savings_interest_income=0.0,
    dividend_income=0.0,
)


@st.composite
def taxed_adults(draw, age):
    """Adults with no earnings whose pensions use up the personal allowance
    and whose interest, at least 7,000, bears tax without earnings."""
    return dict(
        age=age,
        employment_income=0.0,
        state_pension=draw(st.floats(0, 10_000)) if age >= 67 else 0.0,
        private_pension_income=draw(st.floats(12_570, 20_000)),
        property_income=draw(st.floats(0, 20_000)),
        savings_interest_income=draw(st.floats(7_000, 20_000)),
        dividend_income=draw(st.floats(0, 20_000)),
        sublet_income=0.0,
    )


@st.composite
def taxed_families(draw):
    family = draw(families())
    members = [
        (role, draw(taxed_adults(attrs["age"])) if role == "adult" else attrs)
        for role, attrs in family["members"]
    ]
    return dict(family, members=members)


taxed_populations = st.lists(taxed_families(), min_size=1, max_size=4)


def situation(
    units, year, capital_income_scale=1.0, sublet_extra=0.0, savings_extra=0.0
):
    people, benunits, households = {}, {}, {}
    for i, unit in enumerate(units):
        names = []
        for j, (role, attrs) in enumerate(unit["members"]):
            name = f"p{i}_{j}"
            person = {"age": {year: attrs["age"]}}
            if role == "adult":
                for k, v in attrs.items():
                    if k == "age":
                        continue
                    if k in (
                        "property_income",
                        "savings_interest_income",
                        "dividend_income",
                    ):
                        v = v * capital_income_scale
                    if k == "sublet_income" and j == 0:
                        v = v + sublet_extra
                    person[k] = {year: v}
                person["marriage_allowance"] = {year: 0.0}
                if j == 0 and unit["reported"]:
                    person["income_support_reported"] = {year: 1.0}
                    person["housing_benefit_reported"] = {year: 1.0}
            people[name] = person
            names.append(name)
        benunits[f"b{i}"] = {
            "members": names,
            # Universal Credit and tax credits have their own income rules and
            # are held fixed here.
            "universal_credit": {year: unit["universal_credit"]},
            "tax_credits": {year: 0.0},
            "would_claim_uc": {year: False},
        }
        households[f"h{i}"] = {
            "members": names,
            "region": {year: unit["region"]},
            "tenure_type": {year: unit["tenure"]},
            "rent": {year: unit["rent"]},
            "savings": {year: unit["savings"] + savings_extra},
            "council_tax": {year: 1_500.0},
        }
    return {"people": people, "benunits": benunits, "households": households}


def calculate(units, year, variables, **kwargs):
    sim = Simulation(situation=situation(units, year, **kwargs))
    return {v: np.asarray(sim.calculate(v, year), dtype=float) for v in variables}


# The members whose income and tax each test counts.
TEST_MEMBERS = {
    "income_support_applicable_income": "is_claimant_or_partner",
    "housing_benefit_applicable_income": "is_claimant_or_partner",
    "pension_credit_income": "is_claimant_or_partner",
    "council_tax_reduction_applicable_income": (
        "is_council_tax_reduction_applicant_or_partner"
    ),
}
# Each test's earnings disregard, which is capped at net earnings, so it moves
# with the tax on them.
EARNINGS_DISREGARDS = {
    "income_support_applicable_income": "income_support_earnings_disregard",
    "housing_benefit_applicable_income": "housing_benefit_applicable_income_disregard",
    "pension_credit_income": "pension_credit_earnings_disregard",
    "council_tax_reduction_applicable_income": (
        "council_tax_reduction_pensioner_earnings_disregard"
    ),
}
EARNINGS = ["employment_income", "self_employment_income"]


ACTUAL = "income_tax_before_winter_fuel_payment_charge"
NO_WAGES = "pension_credit_income_tax_without_employment_income"
NO_EARNINGS = "pension_credit_income_tax_without_earnings"
ASSESSMENTS = (ACTUAL, NO_WAGES, NO_EARNINGS)
TAX_RESULTS = [
    *ASSESSMENTS,
    "legacy_means_test_uncounted_income_tax_without_earnings",
    "pension_credit_self_employment_income_tax",
    "pension_credit_employment_income_tax",
    "pension_credit_self_employment_deductions",
    "legacy_means_test_deducted_income_tax",
    "national_insurance",
    "housing_benefit_net_earnings",
    "income_support_net_earnings",
    "esa_exempt_work_earnings",
    "council_tax_reduction_income_tax_on_other_counted_income",
    "council_tax_reduction_tax_deduction",
    "rent_a_room_income_tax_without_earnings",
    "pension_credit",
    "housing_benefit",
    "council_tax_reduction",
    "income_support",
] + MEANS_TEST_INCOMES


@st.composite
def tax_unit(draw, supplied=()):
    age = PENSION_AGE if draw(st.booleans()) else WORKING_AGE
    fields = dict(
        age=age,
        employment_income=st.integers(0, 20_000),
        self_employment_income=st.one_of(st.just(0), st.integers(1, 16_000)),
        private_pension_income=st.integers(0, 20_000),
        savings_interest_income=st.one_of(st.just(0), st.integers(1, 8_000)),
        dividend_income=st.integers(0, 8_000),
        property_income=st.integers(0, 8_000),
        sublet_income=st.sampled_from([0, 3_751, 7_500, 8_000, 12_000]),
    )
    if supplied:
        fields.update({name: st.integers(0, 4_000) for name in supplied})
        fields["rent_a_room_income_tax_after_reductions"] = st.integers(0, 1_000)
    return draw(st.lists(st.fixed_dictionaries(fields), min_size=1, max_size=2))


@st.composite
def tax_households(draw):
    # Core accepts one array per input. Both households supply the same
    # assessments, or both leave the model to calculate them.
    unit = tax_unit(draw(st.lists(st.sampled_from(ASSESSMENTS), unique=True)))
    return draw(unit), draw(unit)


@pytest.fixture(scope="module")
def tax_results():
    # Share only the rules. Each comparison builds fresh populations and holders.
    system = CountryTaxBenefitSystem()

    def results(
        *units, year=2026, shared=False, assessments=None, variables=TAX_RESULTS
    ):
        inputs = situation(
            [
                dict(
                    members=[
                        ("adult" if person["age"] >= 18 else "child", person)
                        for person in people
                    ],
                    region="SOUTH_EAST",
                    tenure="RENT_FROM_COUNCIL",
                    rent=7_000,
                    savings=0,
                    reported=True,
                    universal_credit=0,
                )
                for people in units
            ],
            year,
        )
        for unit in inputs["benunits"].values():
            unit["claims_all_entitled_benefits"] = {year: True}
        if shared:
            homes = inputs["households"]
            homes["h0"]["members"] = homes["h0"]["members"] + homes.pop("h1")["members"]
            inputs["benunits"]["b0"]["would_claim_pc"] = {year: True}
            inputs["benunits"]["b1"]["would_claim_pc"] = {year: False}
        for home in inputs["households"].values():
            home["council_tax"] = {year: 2_000}
            home["local_authority"] = {year: "MAIDSTONE"}
        for person in inputs["people"].values():
            person.pop("marriage_allowance", None)
            if 18 <= person["age"][year] < 65:
                person["care_hours"] = {year: 35}
                person["would_claim_carers_allowance"] = {year: False}
        builder = SimulationBuilder()
        builder.set_default_period(year)
        try:
            sim = builder.build_from_dict(system, inputs)
            for name, values in (assessments or {}).items():
                sim.set_input(name, year, values.copy())
            return {
                name: np.array(sim.calculate(name, year), copy=True)
                for name in variables
            }
        finally:
            # Core links the system back to its most recent simulation.
            system.simulation = None

    return results


EMPLOYEE = dict(age=72, employment_income=500, private_pension_income=14_070)
CHILD_BENEFIT = [
    dict(age=70, private_pension_income=25_000, savings_interest_income=45_000),
    dict(age=44, self_employment_income=80_000),
    dict(age=3),
]
SHARED_HOME = (
    [
        dict(age=70, is_benunit_head=True, self_employment_income=40_000),
        dict(age=85, is_benunit_head=False),
    ],
    [
        dict(
            age=85,
            is_benunit_head=True,
            private_pension_income=32_000,
            property_rental_income=3_500,
            property_income=3_300,
            property_finance_costs=1_675,
        )
    ],
)
MARRIED = [
    dict(
        age=72,
        private_pension_income=12_000,
        savings_interest_income=6_000,
        would_claim_marriage_allowance=True,
    ),
    dict(age=72, private_pension_income=14_070, would_claim_marriage_allowance=True),
]


@st.composite
def tax_population(draw):
    # Vectorise the families so each subset needs just one simulation.
    def pensioner():
        return dict(
            age=draw(st.integers(68, 85)),
            employment_income=draw(st.integers(1, 20_000)),
            self_employment_income=draw(st.integers(1, 16_000)),
            private_pension_income=draw(st.integers(1, 20_000)),
            savings_interest_income=draw(st.integers(1, 8_000)),
            dividend_income=draw(st.integers(1, 8_000)),
            property_income=draw(st.integers(1, 8_000)),
        )

    # Exercise the transfer of the Child Benefit charge, Marriage
    # Allowance and a partner with no earnings in every population.
    family = [
        dict(
            CHILD_BENEFIT[0], savings_interest_income=draw(st.integers(36_000, 54_000))
        ),
        dict(CHILD_BENEFIT[1], age=68),
        CHILD_BENEFIT[2],
    ]
    return (
        [dict(age=72, employment_income=12_571)],
        [pensioner()],
        [pensioner(), pensioner()],
        draw(tax_unit()),
        CHILD_BENEFIT,
        family,
        MARRIED,
        [pensioner(), MARRIED[1]],
    )


@settings(max_examples=2, deadline=None, derandomize=True)
@given(tax_population(), st.just(False))
@example(([dict(age=72, employment_income=12_571)],), False)
@example(SHARED_HOME, True)
def test_tax_assessments_round_trip(tax_results, units, shared):
    """Every complete subset of the model's assessments reproduces the original run."""
    options = dict(year=2025 if shared else 2026, shared=shared)
    reference = tax_results(*units, **options)
    for size in range(1, len(ASSESSMENTS) + 1):
        for names in combinations(ASSESSMENTS, size):
            supplied = {name: reference[name] for name in names}
            result = tax_results(*units, **options, assessments=supplied)
            for name in TAX_RESULTS:
                np.testing.assert_allclose(
                    result[name],
                    reference[name],
                    atol=0.01,
                    rtol=0,
                    err_msg=f"{name} with {names}",
                )


@st.composite
def assessed_pensioners(draw):
    excluded = draw(st.booleans())
    people = []
    for i in range(draw(st.integers(1, 2))):
        person = dict(
            age=72,
            employment_income=draw(st.integers(1 if i == 0 else 0, 10_000)),
            self_employment_income=draw(st.one_of(st.just(0), st.integers(1, 16_000))),
            private_pension_income=draw(st.integers(12_570, 20_000)),
        )
        if excluded:
            for name in (
                "savings_interest_income",
                "dividend_income",
                "property_income",
            ):
                person[name] = draw(st.integers(0, 8_000))
        people.append(person)
    return people, draw(st.integers(0, 100)), draw(st.booleans())


@settings(max_examples=4, deadline=None, derandomize=True)
@given(assessed_pensioners())
@example(([dict(age=72, employment_income=12_571)], 50, False))
@example(([EMPLOYEE], 90, False))
@example(([EMPLOYEE, dict(age=72, private_pension_income=14_070)], 25, True))
@example(([dict(EMPLOYEE, self_employment_income=14_000)], 60, True))
def test_tax_deductions_bounded_by_claim_tax(tax_results, case):
    people, percentage, supply_actual = case
    reference = tax_results(people, variables=ASSESSMENTS)
    wages = np.array([p.get("employment_income", 0) > 0 for p in people])
    actual = reference[ACTUAL]
    supplied = {}
    if supply_actual:
        # Vary actual tax on wages, holding a non-earner's assessment
        # fixed even when another person trades.
        actual = actual + 100 * wages
        supplied[ACTUAL] = actual
    profits = np.array([p.get("self_employment_income", 0) > 0 for p in people])
    trade = profits.any()
    if trade:
        # Keep each assessment between its neighbours even when only
        # one is supplied and the other is calculated.
        without = reference[NO_WAGES] * (percentage / 100)
        wages_removed = np.maximum(reference[NO_EARNINGS], without)
    else:
        without = actual * (percentage / 100)
        wages_removed = without
    # Neither Marriage Allowance nor the Child Benefit charge applies
    # here. Removing wages leaves a partner with no wages unaffected.
    wages_removed = np.where(wages, wages_removed, actual)
    without = np.where(wages | profits, without, actual)
    for assessments in (
        {NO_EARNINGS: without},
        {NO_WAGES: wages_removed},
        {NO_EARNINGS: without, NO_WAGES: wages_removed if trade else actual - without},
    ):
        result = tax_results(
            people,
            assessments={**supplied, **assessments},
            variables=[
                "council_tax_reduction_tax_deduction",
                "legacy_means_test_deducted_income_tax",
                "pension_credit_employment_income_tax",
                "pension_credit_self_employment_income_tax",
                "pension_credit_self_employment_deductions",
            ],
        )
        # All adults in these claims are counted by both schemes. There
        # are no payroll reports, Part 2 receipts or non-dependant payments.
        # Pensioners pay no Class 1. CTR replaces tax on profit with a
        # separate notional deduction. Restore the actual profit tax to
        # check the full split against the claim's liability.
        ctr = (
            result["council_tax_reduction_tax_deduction"][0]
            - result["pension_credit_self_employment_deductions"].sum()
            + result["pension_credit_self_employment_income_tax"][0]
        )
        hb = max(0, result["legacy_means_test_deducted_income_tax"].sum())
        assert -0.01 <= ctr <= actual.sum() + 0.01, assessments
        assert 0 <= hb <= actual.sum() + 0.01, assessments
        if not any(
            person.get(source, 0)
            for person in people
            for source in (
                "savings_interest_income",
                "dividend_income",
                "property_income",
            )
        ):
            assert hb == pytest.approx(actual.sum(), abs=0.01)
            assert ctr == pytest.approx(actual.sum(), abs=0.01)
        if not trade:
            assert result["pension_credit_self_employment_income_tax"][0] == 0
            assert result["pension_credit_employment_income_tax"][0] == pytest.approx(
                (actual - without).sum(), abs=0.01
            )


@settings(max_examples=3, deadline=None, derandomize=True)
@given(tax_households(), st.none())
@example(
    (
        [
            dict(
                age=72,
                employment_income=500,
                private_pension_income=14_070,
                savings_interest_income=1,
                legacy_benefits_miscellaneous_income=4_000,
                pension_credit_income_tax_without_employment_income=350,
                rent_a_room_income_tax_after_reductions=100,
            )
        ],
        [
            dict(
                age=72,
                self_employment_income=1,
                other_investment_income=1,
                part_2_capital_income=1,
                sublet_income=9_000,
                pension_credit_income_tax_without_employment_income=0,
                rent_a_room_income_tax_after_reductions=300,
            )
        ],
    ),
    # No trade, no tax on the £1 interest. £350 on the pension and
    # £50 on wages. The rent tax is supplied even without receipts.
    dict(
        pension_credit_self_employment_income_tax=0,
        council_tax_reduction_income_tax_on_other_counted_income=350,
        council_tax_reduction_tax_deduction=400,
        rent_a_room_income_tax_without_earnings=100,
    ),
)
@example(
    (
        [dict(age=72, private_pension_income=14_070, sublet_income=8_000)],
        [dict(age=40, employment_income=20_000)],
    ),
    # The pension uses the allowance. Rent tax is 20% × (£8,000 - £7,500).
    dict(rent_a_room_income_tax_without_earnings=100),
)
def test_other_households_cannot_change_deductions_or_awards(
    tax_results, households, expected
):
    first, second = households
    a, b = tax_results(first), tax_results(second)
    for name, value in (expected or {}).items():
        np.testing.assert_allclose(a[name], [value], atol=0.01, rtol=0, err_msg=name)
    for left, right, units in ((a, b, (first, second)), (b, a, (second, first))):
        joined = tax_results(*units)
        for name in TAX_RESULTS:
            np.testing.assert_array_equal(
                joined[name], np.concatenate([left[name], right[name]]), err_msg=name
            )


@pytest.mark.parametrize(
    "assessments, excluded",
    [
        ({"legacy_means_test_income_tax": [500, 500, 0]}, 100),
        ({ACTUAL: [700, 700, 0]}, 0),
        ({ACTUAL: [700, 700, 0], "legacy_means_test_income_tax": [500, 500, 0]}, 200),
    ],
)
def test_supplied_counted_tax_without_household_earnings(
    tax_results, assessments, excluded
):
    # HB (SPC) Regs 2006 reg 33(12) allows tax on counted income. The
    # pension alone bears £600. Only the first household's supplied split
    # still applies after removing the partner's wages in the second.
    pensioner = dict(age=72, private_pension_income=15_570)
    variable = "legacy_means_test_uncounted_income_tax_without_earnings"
    result = tax_results(
        [pensioner],
        [pensioner, dict(age=72, employment_income=500)],
        assessments=assessments,
        variables=[variable],
    )
    np.testing.assert_array_equal(result[variable], [excluded, 0, 0])


def test_missing_assessment_for_an_earner_counts_as_zero(tax_results):
    employee = [
        dict(
            age=72,
            private_pension_income=14_070,
            employment_income=500,
            savings_interest_income=1,
        )
    ]
    trader = [
        dict(
            age=72,
            self_employment_income=1,
            pension_credit_income_tax_without_employment_income=0,
        )
    ]
    # Core fills the employee's missing entry with zero. With wages to
    # remove, this is indistinguishable from supplying zero deliberately.
    # £400 of tax on wages leaves just £100 of the £260 disregard usable.
    alone = tax_results(employee)
    together = tax_results(employee, trader)
    for name, calculated, missing in (
        ("pension_credit_income_tax_without_earnings", 300, 0),
        ("pension_credit_employment_income_tax", 100, 400),
        ("pension_credit_income", 13_910, 14_070),
    ):
        assert alone[name][0] == calculated
        assert together[name][0] == missing


def test_missing_assessment_for_a_partner_without_earnings(tax_results):
    pensioner = dict(age=72, private_pension_income=14_070)
    employee = dict(pensioner, employment_income=1_000, **{NO_EARNINGS: 300})
    partner = dict(pensioner, savings_interest_income=1)
    # Core puts zero in the missing entry. The partner's £300 pension
    # tax changes the joint award by 20% × £300.
    for person, deduction, award in (
        (partner, 500, 362.84),
        (dict(partner, **{NO_EARNINGS: 300}), 800, 422.84),
    ):
        result = tax_results([employee, person])
        assert result["council_tax_reduction_tax_deduction"][0] == deduction
        assert result["council_tax_reduction"][0] == pytest.approx(award, abs=0.01)


def test_unsupplied_tax_and_awards_match_main(tax_results):
    """Frozen results from 4144ce7131 without tax inputs.

    The MARRIED couple's Council Tax Reduction is worked by hand instead. Their
    £300 of tax is all on the second partner's pension, and the excluded
    interest cannot create a Marriage Allowance transfer. Deduct £300:
    £2,000 - 20% × (£26,070 - £300 - £19,934.20) = £832.84.

    The second family's Housing Benefit is worked by hand too. Its applicable
    amount, (£238 + £87.88 for the child) × 52 = £16,945.76, exceeds its income
    of £16,417, so it gets the £7,000 rent less the lowest non-dependant
    deduction, £20.40 × 52: £5,939.20.
    """
    pensioner = dict(age=72, private_pension_income=14_070)
    results = tax_results(
        [dict(pensioner, savings_interest_income=8_000)],
        [
            dict(age=70, private_pension_income=16_500, savings_interest_income=53_500),
            dict(age=44, self_employment_income=80_000),
            dict(age=3),
        ],
        [
            dict(
                pensioner,
                miscellaneous_income=4_000,
                legacy_benefits_miscellaneous_income=0,
            ),
            dict(pensioner, other_investment_income=1, part_2_capital_income=1),
        ],
        MARRIED,
        [
            dict(pensioner, self_employment_income=1_100),
            dict(pensioner, employment_income=1_000, dividend_income=5_500),
        ],
        [dict(pensioner, sublet_income=8_000)],
    )
    expected = {
        "pension_credit_income_tax_without_earnings": [
            1_000,
            15_821,
            0,
            0,
            1_100,
            300,
            0,
            300,
            300,
            837.50,
            400,
        ],
        "pension_credit_employment_income_tax": [0, 0, 0, 0, 200, 0],
        "pension_credit_self_employment_income_tax": [0, 0, 0, 0, 220, 0],
        "council_tax_reduction_income_tax_on_other_counted_income": [
            300,
            786,
            0,
            0,
            300,
            300,
            0,
            300,
            300,
            300,
            400,
        ],
        "council_tax_reduction_tax_deduction": [300, 786, 600, 300, 800, 400],
        "rent_a_room_income_tax_without_earnings": [0] * 10 + [100],
        "pension_credit": [0] * 6,
        "housing_benefit": [6_702.30, 5_939.20, 2_576.23, 3_206.73, 1_302.23, 2_243.30],
        "council_tax_reduction": [1_908.40, 1_729.60, 478.84, 832.84, 202.84, 536.40],
        "income_support": [0] * 6,
    }
    for name, values in expected.items():
        np.testing.assert_allclose(
            results[name], values, atol=0.01, rtol=0, err_msg=name
        )
    child = tax_results(CHILD_BENEFIT)
    np.testing.assert_array_equal(child[ACTUAL], [15_332, 20_838, 0])
    np.testing.assert_array_equal(child[NO_EARNINGS], [16_035, 0, 0])
    np.testing.assert_array_equal(child["council_tax_reduction_tax_deduction"], [2_486])
    assert child["council_tax_reduction"][0] == pytest.approx(615.95, abs=0.01)

    home = tax_results(*SHARED_HOME, year=2025, shared=True)
    np.testing.assert_array_equal(home[ACTUAL], [5_234, 0, 4_211])
    np.testing.assert_array_equal(home[NO_EARNINGS], [0, 0, 4_386])
    np.testing.assert_array_equal(
        home["council_tax_reduction_tax_deduction"], [5_234, 3_886]
    )


def calculate_with_taxes(units, year, variables, **kwargs):
    """Benefit-unit values of ``variables``, each test's deducted tax summed
    over the members it counts (keyed ``tax:<income>``), and whether anyone in
    the unit has earnings (``earners``)."""
    sim = Simulation(situation=situation(units, year, **kwargs))
    out = {v: np.asarray(sim.calculate(v, year), dtype=float) for v in variables}
    tax = np.asarray(
        sim.calculate("legacy_means_test_deducted_income_tax", year), dtype=float
    )
    for income, members in TEST_MEMBERS.items():
        mask = np.asarray(sim.calculate(members, year), dtype=float)
        out[f"tax:{income}"] = sim.map_result(tax * mask, "person", "benunit")
    # The council tax reduction line deducts each scheme's own measure, a
    # benefit unit total for the applicant and partner, which equals the
    # shared deduction only in the schemes it leaves to the legacy means
    # tests.
    out["tax:council_tax_reduction_applicable_income"] = np.asarray(
        sim.calculate("council_tax_reduction_tax_deduction", year), dtype=float
    )
    earnings = sum(
        np.abs(np.asarray(sim.calculate(v, year), dtype=float)) for v in EARNINGS
    )
    out["earners"] = sim.map_result(earnings, "person", "benunit") > 0
    return out


@PROPERTY_SETTINGS
@given(populations, st.sampled_from(YEARS))
def test_income_from_capital_changes_no_legacy_means_test(units, year):
    disregards = sorted(set(EARNINGS_DISREGARDS.values()))
    routes = [
        "council_tax_reduction_universal_credit_award",
        "housing_benefit_on_passporting_benefit",
    ]
    variables = MEANS_TEST_INCOMES + AWARDS + disregards + routes
    base = calculate_with_taxes(units, year, variables)
    for scale in (0.0, 3.0):
        scaled = calculate_with_taxes(
            units, year, variables, capital_income_scale=scale
        )
        moved = {
            income: (scaled[f"tax:{income}"] - base[f"tax:{income}"])
            + (scaled[EARNINGS_DISREGARDS[income]] - base[EARNINGS_DISREGARDS[income]])
            for income in MEANS_TEST_INCOMES
        }
        steady = np.all(
            [np.abs(moved[income]) < 0.01 for income in MEANS_TEST_INCOMES], axis=0
        )
        # Without earnings, the tax each test deducts does not move.
        assert np.all(steady[~base["earners"]])
        # Where the deducted tax is steady, nothing moves.
        for v in MEANS_TEST_INCOMES + AWARDS:
            np.testing.assert_allclose(
                scaled[v][steady],
                base[v][steady],
                atol=0.01,
                err_msg=f"{v} at scale {scale}",
            )
        # Intended exception: where earnings make it move, each means-test
        # income moves by minus that change, wherever neither run hits a
        # floor and the test uses its own income rules.
        pension_credit_route = (base["pension_credit"] > 0) | (
            scaled["pension_credit"] > 0
        )
        own_rules = {
            "income_support_applicable_income": np.ones_like(steady),
            "pension_credit_income": np.ones_like(steady),
            "housing_benefit_applicable_income": ~pension_credit_route
            & (base["housing_benefit_on_passporting_benefit"] == 0),
            "council_tax_reduction_applicable_income": ~pension_credit_route
            & (base["council_tax_reduction_universal_credit_award"] == 0),
        }
        for income in MEANS_TEST_INCOMES:
            checked = (
                ~steady & own_rules[income] & (base[income] > 0) & (scaled[income] > 0)
            )
            np.testing.assert_allclose(
                (scaled[income] - base[income])[checked],
                -moved[income][checked],
                atol=0.01,
                err_msg=f"{income} decomposition at scale {scale}",
            )


@PROPERTY_SETTINGS
@given(populations, st.sampled_from(YEARS + [2007]))
# A couple 23 years apart: the model presumes the younger, who has the rent,
# to be the elder's child, so the measure counts none of it.
@example(
    [
        dict(
            shape="couple_working",
            members=[
                ("adult", dict(ZERO_INCOME, age=56, sublet_income=0.0)),
                ("adult", dict(ZERO_INCOME, age=33, sublet_income=5_000.0)),
            ],
            region="NORTH_EAST",
            tenure="RENT_PRIVATELY",
            rent=6_000.0,
            savings=0.0,
            reported=False,
            universal_credit=0.0,
        )
    ],
    2026,
)
def test_home_letting_income_bounds(units, year):
    sim = Simulation(situation=situation(units, year))
    counted = np.asarray(sim.calculate("legacy_benefits_home_letting_income", year))
    # The claimant's and partner's rent and ages, which the measure counts.
    counted_member = np.asarray(
        sim.calculate("is_claimant_or_partner", year), dtype=float
    )
    rent = sim.map_result(
        np.asarray(sim.calculate("sublet_income", year)) * counted_member,
        "person",
        "benunit",
    )
    pension_age = (
        sim.map_result(
            np.asarray(sim.calculate("is_SP_age", year), dtype=float) * counted_member,
            "person",
            "benunit",
        )
        > 0
    )
    disregard = 20 if year >= 2009 else np.where(pension_age, 20, 4)
    assert np.all(counted >= 0)
    assert np.all(counted <= rent + 0.01)
    np.testing.assert_allclose(
        counted, np.maximum(0, rent / 52 - disregard) * 52, atol=0.01
    )


@PROPERTY_SETTINGS
@given(populations, st.sampled_from(YEARS), st.floats(1, 10_000))
def test_home_letting_rent_is_monotone(units, year, extra):
    variables = MEANS_TEST_INCOMES + AWARDS
    base = calculate(units, year, variables)
    more = calculate(units, year, variables, sublet_extra=extra)
    for v in MEANS_TEST_INCOMES:
        assert np.all(more[v] >= base[v] - 0.01), v
    for v in AWARDS:
        assert np.all(more[v] <= base[v] + 0.01), v


@PROPERTY_SETTINGS
@given(populations, st.sampled_from(YEARS))
def test_legacy_means_test_income_tax_bounds(units, year):
    variables = [
        "legacy_means_test_income_tax",
        "legacy_means_test_deducted_income_tax",
        "legacy_means_test_uncounted_income_tax_without_earnings",
        "income_tax",
        "income_tax_before_winter_fuel_payment_charge",
        "income_tax_charges",
        "earned_income_tax",
        "savings_income_tax",
        "dividend_income_tax",
        "property_income_tax",
    ]
    v = calculate(units, year, variables)
    tax = v["legacy_means_test_income_tax"]
    assert np.all(tax >= 0)
    assert np.all(tax <= v["income_tax"] + 0.01)
    assert np.all(tax <= v["earned_income_tax"] + 0.01)
    no_capital_tax = (
        v["savings_income_tax"] + v["dividend_income_tax"] + v["property_income_tax"]
    ) == 0
    np.testing.assert_allclose(tax[no_capital_tax], v["income_tax"][no_capital_tax])

    # The tax each test deducts.
    deducted = v["legacy_means_test_deducted_income_tax"]
    pre_charge = v["income_tax_before_winter_fuel_payment_charge"]
    assert np.all(deducted >= -0.01)
    assert np.all(deducted <= pre_charge + 0.01)
    # Within the basic rate band, earnings never lower the tax on income
    # from capital, so the deduction is never below the Step 4 split.
    assert np.all(deducted >= tax - 0.01)

    # Nobody has savings, dividend or property income: it is the pre-charge
    # tax wherever no Step 7 charge applies.
    without_capital = calculate(units, year, variables, capital_income_scale=0.0)
    no_charge = without_capital["income_tax_charges"] == 0
    np.testing.assert_allclose(
        without_capital["legacy_means_test_deducted_income_tax"][no_charge],
        without_capital["income_tax_before_winter_fuel_payment_charge"][no_charge],
        atol=0.01,
    )
    np.testing.assert_allclose(
        without_capital["legacy_means_test_income_tax"],
        without_capital["income_tax"],
        atol=0.01,
    )


@PROPERTY_SETTINGS
@given(taxed_populations, st.sampled_from(YEARS))
def test_deducted_tax_without_earnings_is_the_step_4_split(units, year):
    """Nobody has earnings, and every adult's interest of at least 7,000
    exceeds the 5,000 starting rate for savings and the 1,000 personal savings
    allowance on top of a pension that uses up the personal allowance, so the
    tax on uncounted income is positive and the deduction must leave all of
    it out."""
    v = calculate(
        units,
        year,
        [
            "legacy_means_test_income_tax",
            "legacy_means_test_deducted_income_tax",
            "legacy_means_test_uncounted_income_tax_without_earnings",
            "income_tax_before_winter_fuel_payment_charge",
        ],
    )
    assert (v["legacy_means_test_uncounted_income_tax_without_earnings"] > 0).any()
    # Equal unless the nil floor on the tax on uncounted income binds, where
    # the Step 4 split exceeds the pre-charge tax and the deduction is the
    # pre-charge tax.
    np.testing.assert_allclose(
        v["legacy_means_test_deducted_income_tax"],
        np.minimum(
            v["legacy_means_test_income_tax"],
            v["income_tax_before_winter_fuel_payment_charge"],
        ),
        atol=0.01,
    )
    floor_binds = (
        v["legacy_means_test_income_tax"]
        > v["income_tax_before_winter_fuel_payment_charge"] + 0.01
    )
    np.testing.assert_allclose(
        v["legacy_means_test_deducted_income_tax"][~floor_binds],
        v["legacy_means_test_income_tax"][~floor_binds],
        atol=0.01,
    )


@PROPERTY_SETTINGS
@given(populations, st.sampled_from(YEARS))
def test_the_four_tests_deduct_the_same_income_tax(units, year):
    """Income Support and Housing Benefit deduct, for each person they count,
    the income tax Pension Credit's tax line deducts, and so does the council
    tax reduction line in the schemes council_tax_reduction_tax_deduction
    leaves to the legacy means tests (the English and Welsh working-age
    schemes and outside Great Britain). In Scotland's working-age scheme and
    Great Britain's pensioner schemes, the line applies those schemes' own
    rules and does not respond to that tax. The test recomputes each test's
    income with the person's income tax raised by one pound and compares it
    with the original, so the check reads each formula rather than the
    shared variable. The families have no self-employment income, where
    Pension Credit's notional tax applies."""
    sim = Simulation(situation=situation(units, year))
    people = sim.populations["person"].count
    pension_credit_tax = np.asarray(
        sim.calculate("income_tax_before_winter_fuel_payment_charge", year)
    ) - np.asarray(
        sim.calculate("legacy_means_test_uncounted_income_tax_without_earnings", year)
    )
    np.testing.assert_allclose(
        np.asarray(sim.calculate("legacy_means_test_deducted_income_tax", year)),
        pension_credit_tax,
        atol=0.01,
    )
    # Each test's income responds one-for-one to the shared deduction for the
    # members it counts, and not at all to the Step 4 split.
    bumped = Simulation(situation=situation(units, year))
    bumped.set_input(
        "legacy_means_test_deducted_income_tax",
        year,
        np.asarray(sim.calculate("legacy_means_test_deducted_income_tax", year)) + 1.0,
    )
    split = Simulation(situation=situation(units, year))
    split.set_input(
        "legacy_means_test_income_tax",
        year,
        np.asarray(sim.calculate("legacy_means_test_income_tax", year)) + 1.0,
    )
    split.set_input(
        "legacy_means_test_deducted_income_tax",
        year,
        np.asarray(sim.calculate("legacy_means_test_deducted_income_tax", year)),
    )
    assert people > 0
    for income, members in TEST_MEMBERS.items():
        base = np.asarray(sim.calculate(income, year), dtype=float)
        counted = sim.map_result(
            np.asarray(sim.calculate(members, year), dtype=float), "person", "benunit"
        )
        moved = np.asarray(bumped.calculate(income, year), dtype=float)
        unfloored = (base > 1) & (moved > 0)
        own_rules = (np.asarray(sim.calculate("pension_credit", year)) == 0) | (
            income == "pension_credit_income"
        )
        if income == "housing_benefit_applicable_income":
            own_rules &= (
                np.asarray(
                    sim.calculate("housing_benefit_on_passporting_benefit", year)
                )
                == 0
            )
        if income == "council_tax_reduction_applicable_income":
            own_rules &= (
                np.asarray(
                    sim.calculate("council_tax_reduction_universal_credit_award", year)
                )
                == 0
            )
            # Each family is one benefit unit in its own household.
            region = np.array([unit["region"] for unit in units])
            pensioner = np.asarray(
                sim.calculate("council_tax_reduction_pensioner", year)
            ).astype(bool)
            own_scheme_rules = (region != "NORTHERN_IRELAND") & (
                pensioner | (region == "SCOTLAND")
            )
            counted = np.where(own_scheme_rules, 0.0, counted)
        checked = unfloored & own_rules
        # The earnings disregard is capped at net earnings, so it can fall
        # with them.
        disregard = EARNINGS_DISREGARDS[income]
        disregard_change = np.asarray(
            bumped.calculate(disregard, year), dtype=float
        ) - np.asarray(sim.calculate(disregard, year), dtype=float)
        np.testing.assert_allclose(
            (base - moved)[checked],
            (counted + disregard_change)[checked],
            atol=0.01,
            err_msg=income,
        )
        np.testing.assert_allclose(
            np.asarray(split.calculate(income, year), dtype=float),
            base,
            atol=0.01,
            err_msg=f"{income} reads the Step 4 split",
        )


MAXIMUM_TARIFF_INCOME = 40 * 4.35 * 12
ENGLISH_REGIONS = {"NORTH_EAST", "LONDON"}


@PROPERTY_SETTINGS
@given(populations, st.sampled_from(YEARS), st.floats(1, 20_000))
def test_council_tax_reduction_tariff_income_is_bounded_and_monotone(
    units, year, extra
):
    variables = [
        "council_tax_reduction_tariff_income",
        "council_tax_reduction_pensioner",
        "council_tax_reduction_universal_credit_award",
        "council_tax_reduction_relevant_income_based_benefit",
        "in_receipt_of_guarantee_credit",
        "in_receipt_of_savings_credit_only",
    ]
    base = calculate(units, year, variables)
    more = calculate(units, year, variables, savings_extra=extra)
    tariff = base["council_tax_reduction_tariff_income"]
    assert np.all(tariff >= 0)
    assert np.all(tariff <= MAXIMUM_TARIFF_INCOME + 0.01)
    region = np.array([unit["region"] for unit in units])
    pensioner = base["council_tax_reduction_pensioner"].astype(bool)
    outside_national_schemes = (region == "NORTHERN_IRELAND") | (
        np.isin(region, list(ENGLISH_REGIONS)) & ~pensioner
    )
    assert np.all(tariff[outside_national_schemes] == 0)

    def route(values):
        return (
            values["council_tax_reduction_pensioner"].astype(int) * 16
            + values["council_tax_reduction_universal_credit_award"].astype(int) * 8
            + values["council_tax_reduction_relevant_income_based_benefit"].astype(int)
            * 4
            + values["in_receipt_of_guarantee_credit"].astype(int) * 2
            + values["in_receipt_of_savings_credit_only"].astype(int)
        )

    same_route = route(base) == route(more)
    assert np.all(
        more["council_tax_reduction_tariff_income"][same_route]
        >= tariff[same_route] - 0.01
    )


@PROPERTY_SETTINGS
@given(populations, st.sampled_from(YEARS))
def test_council_tax_reduction_letting_income_matches_the_legacy_measure(units, year):
    """7. Applicant. Where the household head does not apply alone, the
    council tax reduction applicant and partner are the benefit unit's
    claimant and partner, so council_tax_reduction_home_letting_income equals
    legacy_benefits_home_letting_income. (The two use different pension-age
    tests, but the working-age and pension-age disregards have both stood at
    £20 since April 2008.)"""
    v = calculate(
        units,
        year,
        [
            "council_tax_reduction_head_applies_alone",
            "council_tax_reduction_home_letting_income",
            "legacy_benefits_home_letting_income",
        ],
    )
    family = v["council_tax_reduction_head_applies_alone"] == 0
    np.testing.assert_allclose(
        v["council_tax_reduction_home_letting_income"][family],
        v["legacy_benefits_home_letting_income"][family],
        atol=0.01,
    )


# A household head who applies alone: a liable head sharing a benefit unit
# with a young couple flagged as parents and their baby, so the couple are the
# benefit unit's claimant and partner.
head_alone_household = st.fixed_dictionaries(
    dict(
        head_age=st.integers(40, 95),
        parent_ages=st.tuples(st.integers(16, 17), st.integers(16, 17)),
        head_pension=st.floats(0, 20_000),
        head_wages=st.one_of(st.just(0.0), st.floats(0, 20_000)),
        head_rent=st.one_of(st.just(0.0), st.floats(0, 10_000)),
        parent_rent=st.one_of(st.just(0.0), st.floats(0, 10_000)),
        region=st.sampled_from(REGIONS),
    )
)


def head_alone_situation(households, year, head_extra=0.0, parent_extra=0.0):
    people, benunits, homes = {}, {}, {}
    for i, h in enumerate(households):
        head, mother, father, baby = (f"{r}{i}" for r in "hmfb")
        people[head] = {
            "age": {year: h["head_age"]},
            "is_household_head": {year: True},
            "private_pension_income": {year: h["head_pension"]},
            "employment_income": {year: h["head_wages"]},
            "sublet_income": {year: h["head_rent"] + head_extra},
        }
        people[mother] = {
            "age": {year: h["parent_ages"][0]},
            "is_parent": {year: True},
            "is_household_head": {year: False},
            "sublet_income": {year: h["parent_rent"] + parent_extra},
        }
        people[father] = {
            "age": {year: h["parent_ages"][1]},
            "is_parent": {year: True},
            "is_household_head": {year: False},
        }
        people[baby] = {"age": {year: 0}, "is_household_head": {year: False}}
        members = [head, mother, father, baby]
        benunits[f"b{i}"] = {
            "members": members,
            "would_claim_uc": {year: False},
            "universal_credit": {year: 0.0},
            "tax_credits": {year: 0.0},
        }
        homes[f"h{i}"] = {
            "members": members,
            "region": {year: h["region"]},
            "council_tax": {year: 1_500.0},
            "savings": {year: 0.0},
        }
    return {"people": people, "benunits": benunits, "households": homes}


HEAD_ALONE_VARIABLES = [
    "council_tax_reduction_head_applies_alone",
    "council_tax_reduction_pensioner",
    "council_tax_reduction_home_letting_income",
    "legacy_benefits_home_letting_income",
    "council_tax_reduction_applicable_income",
]


def head_alone_values(households, year, **kwargs):
    sim = Simulation(situation=head_alone_situation(households, year, **kwargs))
    values = {
        v: np.asarray(sim.calculate(v, year), dtype=float) for v in HEAD_ALONE_VARIABLES
    }
    # The head comes first of each household's four members.
    values["head_taxable_rent_a_room_income"] = np.asarray(
        sim.calculate("taxable_rent_a_room_income", year), dtype=float
    )[::4]
    return values


@PROPERTY_SETTINGS
@given(
    st.lists(head_alone_household, min_size=1, max_size=4),
    st.sampled_from(YEARS),
    st.floats(1, 5_000),
)
# A Scottish working-age head, whose scheme does not count the rent.
@example(
    [
        dict(
            head_age=50,
            parent_ages=(16, 16),
            head_pension=12_000.0,
            head_wages=0.0,
            head_rent=5_200.0,
            parent_rent=0.0,
            region="SCOTLAND",
        )
    ],
    2026,
    1_000.0,
)
# The couple's first receipts halve the head's rent-a-room limit, so part of
# her own rent becomes taxable and the tax the scheme deducts rises.
@example(
    [
        dict(
            head_age=65,
            parent_ages=(16, 16),
            head_pension=13_819.52,
            head_wages=0.0,
            head_rent=5_254.85,
            parent_rent=0.0,
            region="NORTH_EAST",
        )
    ],
    2025,
    1.0,
)
def test_a_head_applying_alone_counts_only_her_own_letting_income(
    households, year, extra
):
    """7. Applicant. Where the household head applies alone, she is the
    council tax reduction applicant (SI 2012/2885 reg 2(1), Sch 1 para 11):
    her income moves with her own rent from letting part of the home, by the
    change in council_tax_reduction_home_letting_income wherever the scheme
    counts it, and not with the benefit unit's claimant's or partner's. Her
    rent-a-room relief can move the tax the scheme deducts: rent above her
    limit bears tax, and the limit halves once someone else in the household
    also has receipts (rent_a_room_limit). So the equalities hold where her
    taxable rent-a-room income stays the same, and the couple's rent never
    raises her income."""
    base = head_alone_values(households, year)
    assert np.all(base["council_tax_reduction_head_applies_alone"] == 1)
    more_own = head_alone_values(households, year, head_extra=extra)
    more_others = head_alone_values(households, year, parent_extra=extra)
    # Scottish councils count no such income for people under pension age
    # (SSI 2021/249 reg 57(1)).
    region = np.array([h["region"] for h in households])
    counts = ~((region == "SCOTLAND") & (base["council_tax_reduction_pensioner"] == 0))
    income = "council_tax_reduction_applicable_income"
    letting = "council_tax_reduction_home_letting_income"
    taxable = "head_taxable_rent_a_room_income"
    same_tax_own = np.isclose(more_own[taxable], base[taxable], atol=0.01)
    same_tax_others = np.isclose(more_others[taxable], base[taxable], atol=0.01)
    np.testing.assert_allclose(
        (more_own[income] - base[income])[same_tax_own],
        np.where(counts, more_own[letting] - base[letting], 0)[same_tax_own],
        atol=0.02,
    )
    assert np.all(more_own[letting] >= base[letting] - 0.01)
    # Where her own rent with the extra exceeds the £20 weekly disregard, with
    # a margin for float32 rounding, her letting income is positive.
    above = np.array([(h["head_rent"] + extra) / 52 > 20.01 for h in households])
    assert np.all(more_own[letting][above] > 0)
    np.testing.assert_allclose(
        more_others[income][same_tax_others],
        base[income][same_tax_others],
        atol=0.01,
    )
    assert np.all(more_others[income] <= base[income] + 0.01)
    np.testing.assert_allclose(more_others[letting], base[letting], atol=0.01)
    # The couple's own legacy measure does count it, less the £20 weekly
    # disregard.
    parent_rent = np.array([h["parent_rent"] for h in households])
    np.testing.assert_allclose(
        more_others["legacy_benefits_home_letting_income"]
        - base["legacy_benefits_home_letting_income"],
        (
            np.maximum(0, (parent_rent + extra) / 52 - 20)
            - np.maximum(0, parent_rent / 52 - 20)
        )
        * 52,
        atol=0.02,
    )
