"""Properties of Part 2 receipts under the legacy pension-age means tests.

The general Housing Benefit and Council Tax Reduction routes use the
claimant's and partner's combined Part 2 value. Pension Credit counts the
income at every value. The gross income tags identify parts of receipts
already reported elsewhere.
"""

import json
import os
from pathlib import Path
import subprocess
import sys

import numpy as np
import pytest
from hypothesis import HealthCheck, example, given, settings
from hypothesis import strategies as st

from policyengine_uk import Simulation

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")

PROPERTY_SETTINGS = settings(
    max_examples=8,
    deadline=None,
    derandomize=True,
    suppress_health_check=[HealthCheck.too_slow],
)

YEARS = st.sampled_from([2025, 2026])
LOCATIONS = (
    ("SOUTH_EAST", "MAIDSTONE"),
    ("WALES", "CARDIFF"),
    ("SCOTLAND", "GLASGOW_CITY"),
)
NI_LOCATION = ("NORTHERN_IRELAND", "BELFAST")
PC_INCOME = "pension_credit_income"
HB_INCOME = "housing_benefit_applicable_income"
CTR_INCOME = "council_tax_reduction_applicable_income"
INCOME_TESTS = (PC_INCOME, HB_INCOME, CTR_INCOME)
DEEMED_AND_TARIFF = (
    "pension_credit_deemed_income",
    "housing_benefit_tariff_income",
    "council_tax_reduction_tariff_income",
)
NIL_OUTPUTS = (
    INCOME_TESTS
    + DEEMED_AND_TARIFF
    + (
        "universal_credit",
        "housing_benefit",
        "pension_credit",
        "council_tax_reduction",
        "council_tax_reduction_tax_deduction",
        "housing_benefit_eligible",
        "housing_benefit_entitlement",
        "simulated_council_tax_reduction_benunit",
        "council_tax_reduction_income_tax_on_other_counted_income",
    )
)
PART_2_SOURCES = st.sampled_from(
    [
        "miscellaneous_income",
        "other_investment_income",
        "property_income",
        "savings_interest_income",
        "dividend_income",
    ]
)
MONEY = st.integers(0, 4_000)
NIL_TOTALS = dict(
    part_2_capital_income=0,
    part_2_capital_value=0,
)


def pensioner(**inputs):
    return {"age": 70, "state_pension": 4_000, **inputs}


def general_cases(people, savings=0):
    return [(location, people, savings, False) for location in LOCATIONS]


def situation(year, cases, *, rent=5_000, uc_claimants=()):
    people, benunits, households = {}, {}, {}
    for i, ((region, authority), relatives, savings, claim_pc) in enumerate(cases):
        members = []
        for j, person in enumerate(relatives):
            name = f"p{i}_{j}"
            people[name] = {key: {year: value} for key, value in person.items()}
            members.append(name)
        benunits[f"b{i}"] = {
            "members": members,
            "would_claim_pc": {year: claim_pc},
            "would_claim_uc": {year: i in uc_claimants},
            "would_claim_housing_benefit": {year: True},
            "would_claim_council_tax_reduction": {year: True},
        }
        households[f"h{i}"] = {
            "members": members,
            "region": {year: region},
            "local_authority": {year: authority},
            "tenure_type": {year: "RENT_FROM_COUNCIL"},
            "council_tax": {year: 2_000},
            "rent": {year: rent},
            "savings": {year: savings},
        }
    return {"people": people, "benunits": benunits, "households": households}


def base_values(base, situation_inputs, year, variables=NIL_OUTPUTS):
    program = """
import json
from pathlib import Path
import sys

import policyengine_uk

base, year, variables = sys.argv[1:]
assert Path(policyengine_uk.__file__).resolve().parent.parent == Path(base).resolve()
simulation = policyengine_uk.Simulation(situation=json.load(sys.stdin))
print(json.dumps({
    name: simulation.calculate(name, int(year)).tolist()
    for name in json.loads(variables)
}))
"""
    # The lane supplies a clean checkout of the pinned base. Keep the same
    # Python environment and core overlay in the child interpreter.
    base = str(Path(base).resolve())
    pythonpath = os.pathsep.join((base, os.environ.get("PYTHONPATH", "")))
    result = subprocess.run(
        [sys.executable, "-B", "-c", program, base, str(year), json.dumps(variables)],
        cwd=base,
        input=json.dumps(situation_inputs),
        env={**os.environ, "PYTHONPATH": pythonpath},
        check=True,
        text=True,
        stdout=subprocess.PIPE,
    )
    return json.loads(result.stdout)


@PROPERTY_SETTINGS
@given(YEARS, st.integers(0, 20_000), st.integers(0, 25_000), MONEY, MONEY)
def test_nil_part_2_inputs_preserve_means_tests(
    year, savings, pension, earnings, investment
):
    cases = [
        (location, people, cash, claim_pc)
        for location in (*LOCATIONS, NI_LOCATION)
        for people, cash, claim_pc in (
            (
                [
                    pensioner(private_pension_income=pension),
                    pensioner(other_investment_income=investment),
                ],
                savings,
                False,
            ),
            ([{"age": 50, "employment_income": earnings}], savings, False),
            ([pensioner()], savings, True),
            ([pensioner(age=85, state_pension=13_000)], 0, True),
        )
    ]
    explicit_nil = [
        (
            location,
            [
                {
                    **person,
                    **NIL_TOTALS,
                    # Attribution cannot create a receipt or holding on its own.
                    "part_2_capital_income_in_private_pension": pension,
                    "equitable_life_payment_capital": 0,
                    "part_2_capital_income_disregarded": 0,
                }
                for person in people
            ],
            cash,
            claim_pc,
        )
        for location, people, cash, claim_pc in cases
    ]
    base = os.getenv("POLICYENGINE_UK_PART_2_BASE")
    expected = base_values(base, situation(year, cases), year) if base else {}
    simulation = Simulation(situation=situation(year, cases + explicit_nil))
    for variable in NIL_OUTPUTS:
        values = simulation.calculate(variable, year)
        omitted, supplied_nil = np.split(values, 2)
        np.testing.assert_array_equal(omitted, supplied_nil, err_msg=variable)
        if base:
            np.testing.assert_array_equal(omitted, expected[variable], err_msg=variable)


@PROPERTY_SETTINGS
@given(YEARS, PART_2_SOURCES, MONEY, MONEY, MONEY, MONEY, st.integers(-4_000, 0))
@example(2026, "other_investment_income", 3_000, 1_000, 0, 3_000, -2_000)
@example(2026, "miscellaneous_income", 2_000, 0, 1_000, 0, 0)
def test_part_2_income_counts_once_and_respects_reported_sources(
    year, source, reported, pension, requested, private_tag, property_loss
):
    sources = {"property_income": property_loss, source: reported}
    ages_and_income = [
        pensioner(private_pension_income=pension, **sources),
        pensioner(age=68),
    ]
    # Each member has less than £10,000 of Part 2 capital. Their combined
    # £12,000 makes the receipt assessable under the general rules.
    people = [
        {**ages_and_income[0], "part_2_capital_value": 7_000},
        {**ages_and_income[1], "part_2_capital_value": 5_000},
    ]
    tagged = [
        {
            **people[0],
            "part_2_capital_income": requested + private_tag,
            "part_2_capital_income_in_private_pension": private_tag,
        },
        people[1],
    ]
    simulation = Simulation(
        situation=situation(year, general_cases(people) + general_cases(tagged))
    )
    # The excess private tag cannot spill into the other reported source.
    # Private pension and miscellaneous income already count in full.
    expected = 0 if source == "miscellaneous_income" else min(requested, reported)
    for variable in INCOME_TESTS:
        before, after = np.split(simulation.calculate(variable, year), 2)
        change = after - before
        np.testing.assert_array_equal(change, expected, err_msg=variable)
        assert np.all(change <= requested + private_tag)


@PROPERTY_SETTINGS
@given(
    YEARS,
    PART_2_SOURCES,
    MONEY,
    MONEY,
    MONEY,
    st.one_of(st.just(10_000), st.integers(0, 9_999)),
    st.integers(0, 10_000),
)
@example(2025, "miscellaneous_income", 1_000, 2_000, 1_000, 10_000, 6_500)
def test_part_2_disregard_covers_income_at_or_below_threshold(
    year, source, receipt, pension, private_tag, total_value, claimant_share
):
    claimant_value = min(total_value, claimant_share)
    people = [
        pensioner(
            private_pension_income=pension,
            part_2_capital_value=claimant_value,
            **{source: receipt},
        ),
        pensioner(age=68, part_2_capital_value=total_value - claimant_value),
        {"age": 10, "miscellaneous_income": 3_000, "part_2_capital_value": 16_000},
    ]
    tagged = [
        {
            **people[0],
            "part_2_capital_income": receipt + private_tag,
            "part_2_capital_income_in_private_pension": private_tag,
        },
        people[1],
        {**people[2], "part_2_capital_income": 3_000},
    ]
    simulation = Simulation(
        situation=situation(year, general_cases(people) + general_cases(tagged))
    )
    # At or below £10,000 HB and CTR remove both shares that would
    # otherwise count. Pension Credit counts the receipt at every value.
    already_counted = receipt if source == "miscellaneous_income" else 0
    excluded = min(pension, private_tag) + already_counted
    for variable, expected in (
        (PC_INCOME, receipt - already_counted),
        (HB_INCOME, -excluded),
        (CTR_INCOME, -excluded),
    ):
        before, after = np.split(simulation.calculate(variable, year), 2)
        np.testing.assert_array_equal(after - before, expected, err_msg=variable)


@PROPERTY_SETTINGS
@given(YEARS, PART_2_SOURCES, MONEY, MONEY, MONEY, MONEY, st.booleans())
@example(2026, "miscellaneous_income", 2_000, 0, 500, 1_000, False)
def test_part_2_income_change_at_fixed_private_attribution(
    year, source, reported, pension, low, increase, above_threshold
):
    private_tag = pension // 2
    asset_value = 10_001 if above_threshold else 9_000

    def cases(receipt):
        return general_cases(
            [
                pensioner(
                    part_2_capital_income=receipt + private_tag,
                    part_2_capital_income_in_private_pension=private_tag,
                    part_2_capital_value=asset_value,
                    private_pension_income=pension,
                    **{source: reported},
                )
            ]
        )

    simulation = Simulation(
        situation=situation(year, cases(low) + cases(low + increase))
    )
    extra = min(reported, low + increase) - min(reported, low)
    already_counted = extra if source == "miscellaneous_income" else 0
    for variable in INCOME_TESTS:
        before, after = np.split(simulation.calculate(variable, year), 2)
        retained = extra if above_threshold or variable == PC_INCOME else 0
        np.testing.assert_array_equal(
            after - before, retained - already_counted, err_msg=variable
        )


@PROPERTY_SETTINGS
@given(YEARS, st.integers(10_001, 16_000), st.integers(1, 30_000))
def test_part_2_value_does_not_enter_deemed_or_tariff_income(year, savings, value):
    before = general_cases([pensioner()], savings)
    after = general_cases([pensioner(part_2_capital_value=value)], savings)
    simulation = Simulation(situation=situation(year, before + after))
    simulation.calculate("housing_benefit_eligible", year)
    simulation.calculate("simulated_council_tax_reduction_benunit", year)
    for variable in (
        "housing_benefit_assessable_capital",
        "council_tax_reduction_assessable_capital",
    ):
        np.testing.assert_array_equal(
            simulation.calculate(variable, year), savings, err_msg=variable
        )
    # £1 a week for each £500 or part of £500 of ordinary capital over £10,000.
    expected = 52 * ((savings - 10_000 + 499) // 500)
    for variable in DEEMED_AND_TARIFF:
        np.testing.assert_array_equal(
            simulation.calculate(variable, year), expected, err_msg=variable
        )


def test_part_2_capital_limit_follows_pension_credit_award():
    year = 2026
    savings_credit_recipient = pensioner(
        age=85,
        state_pension=12_500,
        other_investment_income=1_000,
        part_2_capital_income=1_000,
        part_2_capital_value=9_000,
    )
    guarantee_credit_recipient = pensioner(
        miscellaneous_income=1_000,
        part_2_capital_income=1_000,
        part_2_capital_value=17_000,
    )
    cases = [
        (location, [recipient], 8_000, True)
        for recipient in (
            savings_credit_recipient,
            savings_credit_recipient,
            guarantee_credit_recipient,
        )
        for location in LOCATIONS
    ]
    inputs = situation(year, cases)
    country_count = len(LOCATIONS)
    for i in range(country_count, 2 * country_count):
        inputs["benunits"][f"b{i}"]["pension_credit_reported_capital"] = {year: 8_000}
    simulation = Simulation(situation=inputs)

    # On savings credit only the Secretary of State counts £12,500 + £1,000
    # = £13,500 even though the trust is worth less than £10,000. The
    # award comes to 0.6 × (£12,376 − £10,819.64) − 0.4 × (£13,500 −
    # £12,376) = £484.216. Both income tests use £13,984.216.
    # The last group receives guarantee credit on £4,000 + £1,000 = £5,000.
    # Councils disregard that group's whole income and capital.
    for variable, expected in (
        ("in_receipt_of_savings_credit_only", [True, True, False]),
        ("in_receipt_of_guarantee_credit", [False, False, True]),
        (PC_INCOME, [13_500, 13_500, 5_000]),
        (HB_INCOME, [13_984.216, 13_984.216, 0]),
        (CTR_INCOME, [13_984.216, 13_984.216, 0]),
    ):
        np.testing.assert_allclose(
            simulation.calculate(variable, year),
            np.repeat(expected, country_count),
            atol=0.01,
            err_msg=variable,
        )

    # HB (SPC) reg 27(6), England Sch 1 para 14, Wales Sch 1 para 8 and
    # Scotland reg 25 use the assessed capital. The model uses £8,000
    # whether it infers the value or takes the report.
    # Council Tax Reduction then pays £2,000 − 0.2 × (£13,984.216 − £13,312).
    # The Guarantee Credit passport gives the full award at any allowance.
    np.testing.assert_array_equal(
        simulation.calculate("council_tax_reduction_applicable_amount", year),
        [13_312] * (2 * country_count) + [12_376, 13_312, 13_312],
    )
    np.testing.assert_array_equal(
        simulation.calculate("housing_benefit_eligible", year),
        np.repeat([True, True, True], country_count),
    )
    np.testing.assert_allclose(
        simulation.calculate("simulated_council_tax_reduction_benunit", year),
        np.repeat([1_865.5568, 1_865.5568, 2_000], country_count),
        atol=0.01,
    )


def test_savings_credit_uses_the_same_capital_with_or_without_a_report():
    year = 2026
    recipient = pensioner(
        age=85,
        state_pension=12_500,
        other_investment_income=1_000,
        part_2_capital_income=1_000,
        part_2_capital_value=11_001,
    )
    cases = [(location, [recipient], 5_000, True) for location in LOCATIONS]
    inputs = situation(year, cases * 2, rent=7_800)
    for index in range(len(cases), 2 * len(cases)):
        inputs["benunits"][f"b{index}"]["pension_credit_reported_capital"] = {
            year: 5_000
        }
    simulation = Simulation(situation=inputs)
    # Savings Credit = 0.6 × (£12,376 − £10,819.64) − 0.4 × (£13,500 −
    # £12,376) = £484.216. CTR withdraws 20% of £13,984.216 − £13,312.
    for variable, expected in (
        ("pension_credit_assessable_capital", 5_000),
        ("in_receipt_of_savings_credit_only", True),
        (PC_INCOME, 13_500),
        ("savings_credit", 484.216),
        (HB_INCOME, 13_984.216),
        ("housing_benefit_eligible", True),
        ("council_tax_reduction_applicable_amount", 13_312),
        ("simulated_council_tax_reduction_benunit", 1_865.5568),
    ):
        np.testing.assert_allclose(
            simulation.calculate(variable, year), expected, atol=0.01, err_msg=variable
        )


def test_scottish_tariff_capital_is_distinct_from_limit_capital():
    # SSI 2012/319 regs 31(11)(b), 40 and 41(2). The council uses £5,000
    # for tariff income but £16,001 for the limit, so it pays no CTR.
    year = 2026
    cases = [(LOCATIONS[2], [pensioner(part_2_capital_value=11_001)], 5_000, False)]
    simulation = Simulation(situation=situation(year, cases))
    name = "council_tax_reduction_assessable_capital"
    np.testing.assert_array_equal(simulation.calculate(name, year), [5_000])
    np.testing.assert_array_equal(
        simulation.calculate("council_tax_reduction", year), [0]
    )
    capital = simulation.tax_benefit_system.get_variable(name)
    assert "tariff" in capital.label.lower()
    assert "simulated_council_tax_reduction_benunit" in capital.documentation


def test_trustee_disregard_uses_each_schemes_amount():
    year = 2026
    recipient = pensioner(
        age=72,
        state_pension=10_000,
        miscellaneous_income=1_560,
        part_2_capital_income=1_560,
        part_2_capital_value=11_000,
        widowed_parents_allowance_reported=780,
    )
    pc = {**recipient, "part_2_capital_income_disregarded": 520}
    councils = {
        **pc,
        "part_2_capital_income_disregarded_for_housing_benefit_supplied": True,
        "part_2_capital_income_disregarded_for_council_tax_reduction_supplied": True,
        "part_2_capital_income_disregarded_for_housing_benefit": 260,
        "part_2_capital_income_disregarded_for_council_tax_reduction": 260,
    }
    # An explicit nil overrides the default independently for each scheme.
    hb_only = {
        **pc,
        "part_2_capital_income_disregarded_for_housing_benefit_supplied": True,
        "part_2_capital_income_disregarded_for_housing_benefit": 0,
    }
    cases = (
        general_cases([recipient])
        + general_cases([councils])
        + general_cases([hb_only])
    )
    simulation = Simulation(situation=situation(year, cases, rent=7_800))
    # Pension Credit counts £260 of the reported allowance. HB and CTR
    # disregard it all. PC disregards £10 × 52 of the trustee fuel payment.
    # SPC Sch IV para 11(3)(b) allows £520. With this synthetic £15 weekly
    # allowance HB and England Sch 5 para 12, Wales Sch 4 para 12 and
    # Scotland Sch 3 para 11 allow £5 × 52 = £260 of the trustee payment.
    for variable, expected in (
        ("income_tax", [0, 0, 0]),
        (PC_INCOME, [11_820, 11_300, 11_300]),
        (HB_INCOME, [11_560, 11_300, 11_560]),
        (CTR_INCOME, [11_560, 11_300, 11_040]),
    ):
        np.testing.assert_array_equal(
            simulation.calculate(variable, year),
            np.repeat(expected, len(LOCATIONS)),
            err_msg=variable,
        )


def test_separate_disregard_flows_through_savings_credit():
    year = 2026
    recipient = pensioner(
        age=85,
        state_pension=12_380,
        miscellaneous_income=100,
        part_2_capital_income=100,
        part_2_capital_value=9_000,
    )
    cases = [
        (
            location,
            [{**recipient, "part_2_capital_income_disregarded": disregard}],
            0,
            True,
        )
        for disregard in (0, 100)
        for location in LOCATIONS
    ]
    simulation = Simulation(situation=situation(year, cases, rent=7_800))
    # The £100 household fuel payment qualifies for the trustee disregard
    # in Pension Credit. Savings Credit rises by 40% of £100.
    for variable, expected in (
        ("income_tax", [0, 0]),
        ("in_receipt_of_savings_credit_only", [True, True]),
        (PC_INCOME, [12_480, 12_380]),
        ("savings_credit", [892.216, 932.216]),
        (HB_INCOME, [13_372.216, 13_312.216]),
        (CTR_INCOME, [13_372.216, 13_312.216]),
    ):
        np.testing.assert_allclose(
            simulation.calculate(variable, year),
            np.repeat(expected, len(LOCATIONS)),
            atol=0.01,
            err_msg=variable,
        )


@PROPERTY_SETTINGS
@given(
    st.sampled_from([9_000, 10_000, 10_001, 12_000]),
    st.sampled_from([0, 1_000, 1_001]),
    st.integers(-100, 3_000),
    st.integers(0, 3_000),
    st.integers(1, 1_500),
    st.integers(1, 1_500),
)
@example(9_000, 1_000, -10, 2_000, 500, 500)
@example(9_000, 1_001, 0, 2_000, 500, 500)
def test_separate_payment_disregard_is_bounded_and_follows_the_income_threshold(
    value, equitable_life, low, increase, other_receipt, pension_receipt
):
    year = 2026
    cases = [
        case
        for disregard in (low, low + increase)
        for case in general_cases(
            [
                pensioner(
                    age=75,
                    miscellaneous_income=other_receipt,
                    private_pension_income=pension_receipt,
                    part_2_capital_income=other_receipt + pension_receipt + 100,
                    part_2_capital_income_in_private_pension=pension_receipt,
                    part_2_capital_value=6_000,
                    part_2_capital_income_disregarded=disregard,
                ),
                pensioner(
                    age=75,
                    part_2_capital_value=value - 6_000,
                    equitable_life_payment_capital=equitable_life,
                ),
            ]
        )
    ]
    simulation = Simulation(situation=situation(year, cases, rent=7_800))
    for variable in (
        "in_receipt_of_guarantee_credit",
        "in_receipt_of_savings_credit_only",
    ):
        np.testing.assert_array_equal(simulation.calculate(variable, year), False)
    np.testing.assert_array_equal(
        simulation.calculate("housing_benefit_pension_age_regulations_apply", year),
        True,
    )
    np.testing.assert_array_equal(
        simulation.calculate("council_tax_reduction_pensioner", year), True
    )
    receipts = other_receipt + pension_receipt
    change = min(max(0, low + increase), receipts) - min(max(0, low), receipts)
    ctr_value = np.array([value, value + equitable_life, value])
    for variable, expected in (
        (PC_INCOME, change),
        (HB_INCOME, change if value > 10_000 else 0),
        (CTR_INCOME, np.where(ctr_value > 10_000, change, 0)),
    ):
        before, after = np.split(simulation.calculate(variable, year), 2)
        np.testing.assert_array_equal(before - after, expected, err_msg=variable)
        assert np.all((before - after >= 0) & (before - after <= increase))


def test_pension_credit_part_2_receipt_counts_once_under_income_source_reform():
    year = 2026
    recipient = pensioner(
        age=72,
        other_investment_income=600,
        part_2_capital_income=600,
        part_2_capital_value=0,
    )
    inputs = situation(
        year,
        [
            (LOCATIONS[0], [person], 0, False)
            for person in (
                recipient,
                {**recipient, "part_2_capital_income_disregarded": 600},
                {**recipient, "savings_interest_income": 600},
                {
                    **recipient,
                    "savings_interest_income": 600,
                    "part_2_capital_income_disregarded": 600,
                },
            )
        ],
        rent=7_800,
    )
    baseline = Simulation(situation=inputs)
    sources = baseline.tax_benefit_system.parameters(
        "2026-04-06"
    ).gov.dwp.pension_credit.guarantee_credit.income
    reform = {
        "gov.dwp.pension_credit.guarantee_credit.income": {
            "2026-01-01.2026-12-31": list(sources) + ["other_investment_income"],
        }
    }
    reformed = Simulation(situation=inputs, reform=reform)
    reformed_sources = reformed.tax_benefit_system.parameters(
        "2026-04-06"
    ).gov.dwp.pension_credit.guarantee_credit.income
    assert "other_investment_income" not in sources
    assert "other_investment_income" in reformed_sources
    # SPC Sch IV para 18 counts the £600 trust income once. The reform
    # already counts it. Ordinary interest stays excluded in both systems.
    for simulation in (baseline, reformed):
        np.testing.assert_array_equal(
            simulation.calculate(PC_INCOME, year), [4_600, 4_000, 4_600, 4_000]
        )

    # If the trust receipt is explicitly in savings instead, the reform
    # also counts the separate £600 of ordinary investment income.
    inputs = situation(
        year,
        [
            (
                LOCATIONS[0],
                [
                    {
                        **recipient,
                        "savings_interest_income": 600,
                        "part_2_capital_income_source": "SAVINGS_INTEREST_INCOME",
                    }
                ],
                0,
                False,
            )
        ],
    )
    explicit = Simulation(situation=inputs, reform=reform)
    np.testing.assert_array_equal(explicit.calculate(PC_INCOME, year), [5_200])


@PROPERTY_SETTINGS
@given(YEARS, PART_2_SOURCES, st.integers(0, 2_000), st.integers(0, 2_000))
def test_nil_separate_payment_disregard_matches_round_one(
    year, source, receipt, pension
):
    # Fix the Part 2 value between the thresholds and omit retained Equitable
    # Life payments. Round one and the current rules then use the same route,
    # pension amounts, capital and tax when the separate disregard is nil.
    recipient = pensioner(
        age=72,
        private_pension_income=pension,
        part_2_capital_income=receipt + pension,
        part_2_capital_income_in_private_pension=pension,
        part_2_capital_value=11_000,
        **{source: receipt},
    )
    cases = [
        (location, [person], 1_000, claim_pc)
        for location in LOCATIONS
        for person, claim_pc in (
            (recipient, False),
            (recipient, True),
            (
                pensioner(
                    age=85,
                    state_pension=12_400,
                    other_investment_income=min(receipt, 300),
                    part_2_capital_income=min(receipt, 300),
                    part_2_capital_value=11_000,
                ),
                True,
            ),
        )
    ]
    explicit_nil = [
        (
            location,
            [{**person, "part_2_capital_income_disregarded": 0}],
            savings,
            claim_pc,
        )
        for location, [person], savings, claim_pc in cases
    ]
    variables = NIL_OUTPUTS + (
        "pension_credit_entitlement",
        "savings_credit",
        "savings_credit_income",
        "guarantee_credit",
        "is_guarantee_credit_eligible",
        "in_receipt_of_guarantee_credit",
        "in_receipt_of_savings_credit_only",
        "housing_benefit_savings_credit_only_income",
        "housing_benefit_non_dep_deductions",
        "housing_benefit_non_dep_deduction_exempt",
        "council_tax_reduction_non_dep_deductions",
        "council_tax_reduction_non_dep_deduction_exempt",
        "uc_non_dep_deductions",
        "uc_non_dep_deduction_exempt",
        "winter_fuel_payment_charge",
        "income_tax",
        "tv_licence_free_licence_share",
        "would_receive_warm_home_discount",
        "is_scp_eligible",
    )
    round_one = os.getenv("POLICYENGINE_UK_PART_2_ROUND_ONE")
    expected = (
        base_values(round_one, situation(year, cases, rent=7_800), year, variables)
        if round_one
        else {}
    )
    simulation = Simulation(situation=situation(year, cases + explicit_nil, rent=7_800))
    for variable in variables:
        implicit, explicit = np.split(simulation.calculate(variable, year), 2)
        np.testing.assert_array_equal(implicit, explicit, err_msg=variable)
        if round_one:
            np.testing.assert_array_equal(
                implicit, expected[variable], err_msg=variable
            )


@PROPERTY_SETTINGS
@given(
    st.integers(1_001, 3_500),
    st.integers(1, 1_000),
    st.integers(0, 10_000),
)
@example(3_000, 1_000, 10_000)
def test_part_2_private_pension_disregard_reduces_income_net_of_share_tax(
    pension, share, value
):
    year = 2026
    person = pensioner(
        age=72,
        state_pension=12_570,
        private_pension_income=pension,
        part_2_capital_value=value,
    )
    tagged = {
        **person,
        "part_2_capital_income": share,
        "part_2_capital_income_in_private_pension": share,
    }
    cases = general_cases([person]) + general_cases([tagged])
    simulation = Simulation(situation=situation(year, cases, rent=7_800))

    # State Pension uses the personal allowance. The private pension lies
    # wholly in the 20% basic band in England and Wales and the 19% Scottish
    # starter band, which extends to £3,967 after the allowance (S6M-20844).
    rates = np.array([0.20, 0.20, 0.19])
    share_tax = share * rates
    for output in (HB_INCOME, CTR_INCOME):
        before, after = np.split(simulation.calculate(output, year), 2)
        fall = before - after
        np.testing.assert_allclose(fall, share - share_tax, atol=0.01, rtol=0)
        assert np.all((fall >= 0) & (fall <= share))

    before, after = np.split(
        simulation.calculate("council_tax_reduction_tax_deduction", year), 2
    )
    np.testing.assert_allclose(before - after, share_tax, atol=0.01, rtol=0)
    np.testing.assert_allclose(
        simulation.calculate("income_tax", year),
        np.tile(pension * rates, 2),
        atol=0.01,
        rtol=0,
    )
    assert simulation.branches == {}


def test_part_2_private_pension_share_tax_recalculates_supplied_tax_subtotals():
    year = 2026
    person = pensioner(
        age=72,
        state_pension=12_570,
        private_pension_income=3_000,
        part_2_capital_value=10_000,
        part_2_capital_income=1_000,
        part_2_capital_income_in_private_pension=1_000,
    )
    for subtotal, expected_ctr in (
        ("income_tax_pre_charges", 14_270),
        ("earned_income_tax", 14_270),
        ("legacy_means_test_income_tax", 14_170),
    ):
        cases = [(LOCATIONS[0], [person], 0, False)]
        simulation = Simulation(situation=situation(year, cases, rent=7_800))
        simulation.set_input(subtotal, year, [500])

        # HB deducts £500 less the £200 share of calculated tax. CTR
        # uses the same deduction except where the override applies only to HB.
        for variable, expected in (
            (HB_INCOME, 14_270),
            (CTR_INCOME, expected_ctr),
            (subtotal, 500),
        ):
            np.testing.assert_allclose(
                simulation.calculate(variable, year),
                [expected],
                atol=0.01,
                rtol=0,
                err_msg=f"{subtotal}: {variable}",
            )
        assert simulation.branches == {}


@pytest.mark.parametrize(
    "subtotal, amount",
    [
        ("adjusted_net_income", 15_570),
        ("taxable_pension_income", 3_000),
        ("earned_taxable_income", 3_000),
    ],
)
def test_pension_share_tax_recalculates_taxable_income(subtotal, amount):
    year = 2026
    recipient = pensioner(
        age=72,
        state_pension=12_570,
        private_pension_income=3_000,
        part_2_capital_value=10_000,
        part_2_capital_income=1_000,
        part_2_capital_income_in_private_pension=1_000,
    )
    cases = [(LOCATIONS[0], [recipient], 0, False)]
    simulation = Simulation(situation=situation(year, cases, rent=7_800))
    simulation.set_input(subtotal, year, [amount])
    # HB (SPC) reg 33(12) and England Sch 1 para 17(13). The councils
    # deduct 20% of £2,000 after excluding the £1,000 pension share.
    np.testing.assert_array_equal(
        [simulation.calculate(name, year)[0] for name in (HB_INCOME, CTR_INCOME)],
        [14_170, 14_170],
    )
    np.testing.assert_array_equal(simulation.calculate(subtotal, year), [amount])
    np.testing.assert_array_equal(simulation.calculate("income_tax", year), [600])
    assert simulation.branches == {}


def test_pension_share_tax_cannot_consume_partners_deduction():
    year = 2026
    recipient = pensioner(age=72, state_pension=12_570, private_pension_income=3_000)
    people = [
        {
            **recipient,
            "part_2_capital_value": 10_000,
            "part_2_capital_income": 1_000,
            "part_2_capital_income_in_private_pension": 1_000,
            "income_tax_before_winter_fuel_payment_charge": 100,
        },
        {**recipient, "income_tax_before_winter_fuel_payment_charge": 600},
    ]
    cases = [(LOCATIONS[0], people, 0, False)]
    simulation = Simulation(situation=situation(year, cases, rent=7_800))
    # The £200 calculated tax on the share can remove only the first
    # person's £100. The partner keeps £600. £31,140 − £1,000 − £600.
    np.testing.assert_array_equal(
        [simulation.calculate(name, year)[0] for name in (HB_INCOME, CTR_INCOME)],
        [29_540, 29_540],
    )
    np.testing.assert_array_equal(
        simulation.calculate("council_tax_reduction_tax_deduction", year), [600]
    )


def test_excluded_pension_share_and_partners_marriage_allowance():
    year = 2026
    people = [
        pensioner(
            state_pension=11_310,
            private_pension_income=2_000,
            part_2_capital_income=2_000,
            part_2_capital_income_in_private_pension=2_000,
            part_2_capital_value=10_000,
        ),
        pensioner(state_pension=15_570),
    ]
    simulation = Simulation(
        situation=situation(year, [(LOCATIONS[0], people, 0, False)])
    )
    # SI 2012/2885 Sch 1 para 17(13). The couple pays £148 on the pension
    # share and £600 on the second partner's State Pension. There is no
    # Marriage Allowance transfer, and leaving out the share cannot create
    # one. Council Tax Reduction deducts £600: £26,880 - £600 = £26,280.
    # HB (SPC) reg 33(12) likewise keeps the actual election under ITA s.55B.
    for variable, expected in (
        ("income_tax", [148, 600]),
        ("council_tax_reduction_tax_deduction", [600]),
        (HB_INCOME, [26_280]),
        (CTR_INCOME, [26_280]),
    ):
        np.testing.assert_allclose(
            simulation.calculate(variable, year), expected, atol=0.01
        )


def test_part_2_private_pension_share_tax_excludes_earnings():
    year = 2026
    untagged = pensioner(
        age=72,
        state_pension=12_570,
        private_pension_income=3_000,
        employment_income=35_000,
        part_2_capital_value=10_000,
        part_2_capital_income=0,
        part_2_capital_income_in_private_pension=0,
        # Isolate tax on income from any winter fuel payment recovery.
        winter_fuel_payment=0,
    )
    tagged = {
        **untagged,
        "part_2_capital_income": 1_000,
        "part_2_capital_income_in_private_pension": 1_000,
    }
    cases = [(LOCATIONS[0], [person], 0, False) for person in (untagged, tagged)]
    simulation = Simulation(situation=situation(year, cases, rent=7_800))

    # With earnings, £300 of the pension is in the 40% band. With
    # earnings zeroed, taxing the entire share at 20% restores £200.
    np.testing.assert_allclose(
        simulation.calculate("income_tax", year), [7_660, 7_660], atol=0.01, rtol=0
    )
    for variable, expected_fall in (
        (HB_INCOME, 800),
        (CTR_INCOME, 800),
        ("council_tax_reduction_tax_deduction", 200),
    ):
        before, after = simulation.calculate(variable, year)
        np.testing.assert_allclose(
            before - after, expected_fall, atol=0.01, rtol=0, err_msg=variable
        )
    assert simulation.branches == {}


@pytest.mark.parametrize(
    "subtotal, supplied",
    [
        ("adjusted_net_income", [14_570, 14_570]),
        ("taxable_miscellaneous_income", [2_000, 2_000]),
        ("earned_taxable_income", [2_000, 2_000]),
        ("income_tax_before_winter_fuel_payment_charge", [400, 380]),
    ],
)
def test_ctr_counts_only_tax_on_retained_receipts_with_supplied_tax_bases(
    subtotal, supplied
):
    year = 2026
    recipient = pensioner(
        age=72,
        state_pension=12_570,
        miscellaneous_income=2_000,
        part_2_capital_income=1_260,
        part_2_capital_income_disregarded=260,
    )
    cardiff = dict(
        recipient, part_2_capital_value=10_000, equitable_life_payment_capital=1
    )
    glasgow = dict(recipient, part_2_capital_value=12_000)
    cases = [
        (LOCATIONS[1], [cardiff], 0, False),
        (LOCATIONS[2], [glasgow], 0, False),
    ]
    simulation = Simulation(situation=situation(year, cases))
    simulation.set_input(subtotal, year, supplied)
    # WSI 2013/3029 Sch 1 para 11(13) and SSI 2012/319 reg 31(12).
    # £740 outside the trust plus £1,000 retained bears 20% or 19% tax.
    for variable, expected in (
        (CTR_INCOME, [13_962, 13_979.40]),
        ("council_tax_reduction_tax_deduction", [348, 330.60]),
        (subtotal, supplied),
        ("income_tax", [400, 380]),
    ):
        np.testing.assert_allclose(
            simulation.calculate(variable, year),
            expected,
            atol=0.01,
            rtol=0,
            err_msg=variable,
        )
    assert simulation.branches == {}


def test_ctr_adjusts_supplied_liability_only_for_the_tagged_benefit_unit():
    year = 2026
    recipient = pensioner(
        age=72,
        state_pension=12_570,
        miscellaneous_income=2_000,
        income_tax_before_winter_fuel_payment_charge=350,
    )
    tagged = dict(recipient, part_2_capital_value=12_000, part_2_capital_income=1_000)
    excluded = dict(tagged, part_2_capital_value=10_000)
    cases = [
        (LOCATIONS[1], [person], 0, False) for person in (recipient, tagged, excluded)
    ]
    simulation = Simulation(situation=situation(year, cases))
    # Only the last unit excludes £1,000 of the £2,000, reducing the
    # supplied £350 deduction by £200 at the basic rate.
    np.testing.assert_array_equal(
        simulation.calculate("council_tax_reduction_tax_deduction", year),
        [350, 350, 150],
    )
    np.testing.assert_array_equal(
        simulation.calculate("income_tax_before_winter_fuel_payment_charge", year),
        [350, 350, 350],
    )


@pytest.mark.parametrize("year, allowance", [(2025, 4_801.68), (2026, 5_098.80)])
def test_untagged_means_tests_with_positive_universal_credit(year, allowance):
    locations = (*LOCATIONS, NI_LOCATION, ("SOUTH_EAST", "OXFORD"))
    uc_cases = [
        (location, people, savings, False)
        for people, savings in (
            ([{"age": 50}], 0),
            ([{"age": 50, "employment_income": 2_000}], 500),
            ([{"age": 40}, {"age": 39}], 0),
            ([{"age": 50, "employment_income": 12_000}], 1_000),
        )
        for location in locations
    ]
    pension_cases = [
        (location, people, savings, claim_pc)
        for people, savings, claim_pc in (
            ([pensioner()], 0, True),
            ([pensioner(age=85, state_pension=12_500)], 5_000, True),
            (
                [pensioner(state_pension=12_570, savings_interest_income=8_000)],
                0,
                False,
            ),
            ([pensioner(private_pension_income=3_000), pensioner()], 11_000, False),
        )
        for location in locations
    ]
    inputs = situation(
        year, uc_cases + pension_cases, rent=0, uc_claimants=range(len(uc_cases))
    )
    simulation = Simulation(situation=inputs)
    # DWP single 25+ standard allowance, £400.14 or £424.90 per month.
    np.testing.assert_allclose(
        simulation.calculate("universal_credit", year)[: len(locations)],
        allowance,
        atol=0.01,
        rtol=0,
    )
    base = os.getenv("POLICYENGINE_UK_PART_2_BASE")
    if base:
        expected = base_values(base, inputs, year)
        for variable in NIL_OUTPUTS:
            np.testing.assert_array_equal(
                simulation.calculate(variable, year),
                expected[variable],
                err_msg=variable,
            )


def test_savings_tax_rebuilds_supplied_basic_rate_band():
    year = 2026
    recipient = pensioner(
        age=72,
        state_pension=12_570,
        savings_interest_income=8_000,
        basic_rate_savings_income=2_000,
        part_2_capital_income=7_000,
        part_2_capital_value=12_000,
    )
    simulation = Simulation(
        situation=situation(year, [(LOCATIONS[0], [recipient], 0, False)])
    )
    # On the counted receipts only £1,000 lies above the two allowances.
    for variable in INCOME_TESTS:
        np.testing.assert_array_equal(simulation.calculate(variable, year), [19_370])
    np.testing.assert_array_equal(
        simulation.calculate("basic_rate_savings_income", year), [2_000]
    )
    np.testing.assert_array_equal(simulation.calculate("income_tax", year), [400])


def test_childs_tag_does_not_reprice_applicants_supplied_ctr_tax():
    year = 2026
    applicant = pensioner(
        age=72,
        state_pension=12_570,
        miscellaneous_income=2_000,
        income_tax_before_winter_fuel_payment_charge=350,
    )
    child = {"age": 10, "miscellaneous_income": 520}
    tagged = dict(child, part_2_capital_income=520, part_2_capital_value=12_000)
    cases = [
        (LOCATIONS[0], [applicant, dependent], 0, False)
        for dependent in (child, tagged)
    ]
    simulation = Simulation(situation=situation(year, cases))
    # Only the applicant and partner can have Part 2 receipts in this assessment.
    np.testing.assert_array_equal(
        simulation.calculate("council_tax_reduction_tax_deduction", year), [350, 350]
    )


def test_hb_pension_share_keeps_full_income_for_marriage_allowance():
    # ITA 2007 s.55B(2)(b). A penny of higher-rate income prevents
    # the £252 reduction even when HB disregards £600 of the pension.
    cases = []
    expected = []
    for gross in (50_269.99, 50_270, 50_270.01):
        recipient = dict(
            age=72,
            private_pension_income=gross,
            part_2_capital_income=600,
            part_2_capital_income_in_private_pension=600,
            part_2_capital_value=10_000,
        )
        spouse = dict(age=71)
        retained = gross - 600
        tax = (retained - 12_570) * 0.20 - (252 if gross <= 50_270 else 0)
        for pair in ([recipient, spouse], [spouse, recipient]):
            cases.append((LOCATIONS[0], pair, 0, False))
            expected.append(retained - tax)
    simulation = Simulation(situation=situation(2026, cases))
    np.testing.assert_allclose(
        simulation.calculate(HB_INCOME, 2026), expected, atol=0.01, rtol=0
    )


def test_hb_pension_share_tax_at_capital_limit_and_with_defaults():
    # Reg 33(12) and Sch 5 para 24. Retained tax is £93.20 below
    # or at the limit. Above it all £213.20 remains deductible.
    recipient = dict(
        age=72,
        private_pension_income=13_636,
        part_2_capital_income=600,
        part_2_capital_income_in_private_pension=600,
    )
    people = [
        dict(recipient, part_2_capital_value=value)
        for value in (9_999.99, 10_000, 10_000.01)
    ]
    people.append(
        dict(
            age=72,
            private_pension_income=13_636,
            part_2_capital_income_in_private_pension=0,
            **NIL_TOTALS,
        )
    )
    cases = [(LOCATIONS[0], [person], 0, False) for person in people]
    simulation = Simulation(situation=situation(2027, cases))
    np.testing.assert_allclose(
        simulation.calculate(HB_INCOME, 2027),
        [12_942.80, 12_942.80, 13_422.80, 13_422.80],
        atol=0.01,
        rtol=0,
    )
    np.testing.assert_allclose(
        simulation.calculate(PC_INCOME, 2027), [13_422.80] * 4, atol=0.01, rtol=0
    )


def test_hb_pension_share_keeps_partial_taper_and_caps_removed_tax():
    # £180 over the full pension leaves £94 - £60 = £34 relief.
    # Retained tax is 20% of £546.40 less £34 = £75.28. The excluded
    # £100 bears £20, limited to £10 for the lower supplied assessment.
    cases = []
    for assessment in (95.28, 10):
        person = dict(
            age=72,
            private_pension_income=13_216.40,
            part_2_capital_income=100,
            part_2_capital_income_in_private_pension=100,
            part_2_capital_value=10_000,
            income_tax_before_winter_fuel_payment_charge=assessment,
        )
        cases.append((LOCATIONS[0], [person], 0, False))
    simulation = Simulation(situation=situation(2027, cases))
    np.testing.assert_allclose(
        simulation.calculate(HB_INCOME, 2027),
        [13_041.12, 13_116.40],
        atol=0.01,
        rtol=0,
    )


def test_hb_pension_share_keeps_personal_allowance_taper():
    # ITA 2007 s.35(2)-(3). £2 above £100,000 costs £1 of allowance.
    # The first £37,700 of taxable pension bears 20%, the rest 40%.
    cases = []
    expected = []
    for gross in (99_999.99, 100_000, 100_000.01, 100_002):
        person = dict(
            age=72,
            private_pension_income=gross,
            winter_fuel_payment=0,
            part_2_capital_income=600,
            part_2_capital_income_in_private_pension=600,
            part_2_capital_value=10_000,
        )
        cases.append((LOCATIONS[0], [person], 0, False))
        allowance = 12_569 if gross == 100_002 else 12_570
        retained = gross - 600
        expected.append(retained - 7_540 - (retained - allowance - 37_700) * 0.4)
    simulation = Simulation(situation=situation(2026, cases))
    np.testing.assert_allclose(
        simulation.calculate(HB_INCOME, 2026), expected, atol=0.01, rtol=0
    )


def test_hb_pension_share_at_pension_tax_allowance_taper_limits():
    # Treasury explainer, 28 October 2026. The £94 reduction falls
    # by £1 per £3 of full income and cannot exceed the remaining tax.
    cases = []
    expected = []
    for limit in (13_036.40, 13_318.40):
        for delta in (-0.01, 0, 0.01):
            gross = limit + delta
            person = dict(
                age=72,
                private_pension_income=gross,
                part_2_capital_income=100,
                part_2_capital_income_in_private_pension=100,
                part_2_capital_value=10_000,
            )
            cases.append((LOCATIONS[0], [person], 0, False))
            relief = max(0, 94 - max(0, gross - 13_036.40) / 3)
            retained = gross - 100
            expected.append(retained - max(0, (retained - 12_570) * 0.20 - relief))
    simulation = Simulation(situation=situation(2027, cases))
    np.testing.assert_allclose(
        simulation.calculate(HB_INCOME, 2027), expected, atol=0.01, rtol=0
    )


def tagged_pension(gross, **inputs):
    return dict(
        age=72,
        private_pension_income=gross,
        part_2_capital_income=600,
        part_2_capital_income_in_private_pension=600,
        part_2_capital_value=10_000,
        **inputs,
    )


def test_hb_working_pensioner_with_marriage_allowance():
    people = [
        tagged_pension(13_600, employment_income=10_000),
        dict(age=72, private_pension_income=12_500),
    ]
    cases = [(LOCATIONS[0], people, 0, False)]
    simulation = Simulation(situation=situation(2026, cases, rent=15_600))
    # Reg 33(12). Tax on retained income is (23,000 - 12,570) × 20%
    # less £252, plus £238 for the giver. £35,500 - £520 - £2,072.
    assert simulation.calculate(HB_INCOME, 2026)[0] == 32_908.0000
    # £15,600 - 65% × (£32,908 - £383.35 × 52).
    assert simulation.calculate("housing_benefit", 2026)[0] == pytest.approx(
        7_167.0300, abs=0.001
    )


def test_hb_pension_share_with_cps_supplied_allowances():
    people = [
        tagged_pension(
            14_000,
            allowances=12_570,
            marriage_allowance_relinquished=0,
            cps_baseline_marriage_allowance_debit=0,
        ),
        dict(
            age=72,
            private_pension_income=5_000,
            allowances=11_310,
            marriage_allowance_relinquished=1_260,
            cps_baseline_marriage_allowance_debit=1_260,
        ),
    ]
    inputs = situation(2026, [(LOCATIONS[0], people, 0, False)])
    inputs["benunits"]["b0"]["is_married"] = {2026: True}
    prefix = "gov.contrib.cps.marriage_tax_reforms.expanded_ma"
    span = "2026-01-01.2026-12-31"
    reform = {
        f"{prefix}.ma_rate": {span: 1},
        f"{prefix}.remove_income_condition": {span: True},
        f"{prefix}.max_child_age": {span: 0},
    }
    simulation = Simulation(situation=inputs, reform=reform)
    # £11,310 + £1,260 - £5,000 transfers £7,570. Neither pays tax.
    assert simulation.calculate(HB_INCOME, 2026)[0] == 18_400.0000


def test_hb_pension_share_northern_ireland_and_other_receipts():
    cases = [
        (NI_LOCATION, [tagged_pension(13_636)], 0, False),
        (LOCATIONS[0], [tagged_pension(13_636, employment_income=40_000)], 0, False),
        (
            LOCATIONS[0],
            [
                dict(
                    age=72,
                    private_pension_income=12_700,
                    miscellaneous_income=2_000,
                    part_2_capital_income=2_000,
                    part_2_capital_value=10_000,
                )
            ],
            0,
            False,
        ),
    ]
    simulation = Simulation(situation=situation(2027, cases, rent=9_000))
    # NI reg 31(11). £13,036 - 20% × £466. With wages, deduct
    # £8,886.40 - £120 beneath earnings and the £260 disregard.
    # Miscellaneous receipts alone still trigger a fresh allowance.
    ni, wages, misc = simulation.calculate(HB_INCOME, 2027)
    assert ni == pytest.approx(12_942.8000, abs=0.001)
    assert wages / 12 == pytest.approx(44_009.6000 / 12, abs=0.001)
    assert misc == 12_700.0000


def test_hb_pension_share_beside_tax_taken_from_sick_pay():
    # £13,700 + £3,000 - £12,570 at 20%, less £252, is £574, all of it taken
    # from the sick pay (SR 2006/406 regs 31(11), 33(1)(h) and 34(2)(a)).
    cases = [
        (
            NI_LOCATION,
            [
                tagged_pension(
                    13_700,
                    employment_income=pay,
                    statutory_sick_pay=3_000 - pay,
                    employment_income_tax_paid=574,
                ),
                dict(age=72, private_pension_income=5_000),
            ],
            0,
            False,
        )
        for pay in (0, 1)
    ]
    inputs = situation(2026, cases, rent=13_000)
    for unit in inputs["benunits"].values():
        unit["is_married"] = {2026: True}
    counted = Simulation(situation=inputs).calculate(HB_INCOME, 2026)
    # The pension without its £600 share, less £10 a week off the pay.
    law = 13_100 + 3_000 + 5_000 - 520 - 574
    assert counted == pytest.approx([law, law], abs=0.005)


def test_hb_pension_share_beside_payroll_tax_the_means_test_leaves_out():
    # £23,700 - £12,570 at 20%, less £252, is £1,974. In Northern Ireland and
    # beside a trade the means test uses a payroll report only for what it has
    # above the estimate. (Location, trade,
    # spouse's pension, tax taken from the wages, tax by law.) With £12,400 the
    # spouse pays 20% × (£12,400 - £11,310) = £218 after giving up £1,260.
    rows = [
        (NI_LOCATION, 0, 5_000, 1_974, 1_974),
        (NI_LOCATION, 0, 12_400, 1_974, 1_974 + 218),
        (NI_LOCATION, 0, 12_400, 1_862, 1_862 + 218),
        # £13,830 of allowances and relief covers the pension: at most £120.
        (NI_LOCATION, 0, 12_400, 1_854, 1_854 + 218),
        # The trading allowance covers the £100, so the wages bore all the tax.
        (LOCATIONS[0], 100, 5_000, 1_974, 1_974),
        (LOCATIONS[0], 0, 5_000, 1_974, 1_974),
    ]
    cases = [
        (
            location,
            [
                tagged_pension(
                    13_700,
                    employment_income=10_000,
                    self_employment_income=trade,
                    employment_income_tax_paid=payroll,
                ),
                dict(age=72, private_pension_income=spouse),
            ],
            0,
            False,
        )
        for location, trade, spouse, payroll, _ in rows
    ]
    inputs = situation(2026, cases, rent=13_000)
    for unit in inputs["benunits"].values():
        unit["is_married"] = {2026: True}
    counted = Simulation(situation=inputs).calculate(HB_INCOME, 2026)
    # The pension without its £600 share, less £10 a week off the pay.
    expected = [
        13_100 + 10_000 + trade + spouse - 520 - tax
        for _, trade, spouse, _, tax in rows
    ]
    assert counted == pytest.approx(expected, abs=0.005)
