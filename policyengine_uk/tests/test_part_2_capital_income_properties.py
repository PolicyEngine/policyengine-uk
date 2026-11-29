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
from hypothesis import HealthCheck, example, given, settings
from hypothesis import strategies as st

from policyengine_uk import Simulation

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
        "housing_benefit_eligible",
        "housing_benefit_entitlement",
        "simulated_council_tax_reduction_benunit",
        "council_tax_reduction_income_tax_on_other_counted_income",
    )
)
UNCOUNTED_SOURCES = st.sampled_from(
    ["miscellaneous_income", "other_investment_income", "property_income"]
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


def situation(year, cases):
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
            "would_claim_uc": {year: False},
            "would_claim_housing_benefit": {year: True},
            "would_claim_council_tax_reduction": {year: True},
        }
        households[f"h{i}"] = {
            "members": members,
            "region": {year: region},
            "local_authority": {year: authority},
            "tenure_type": {year: "RENT_FROM_COUNCIL"},
            "council_tax": {year: 2_000},
            "rent": {year: 5_000},
            "savings": {year: savings},
        }
    return {"people": people, "benunits": benunits, "households": households}


def base_values(base, situation_inputs, year):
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
    pythonpath = os.pathsep.join((base, os.environ.get("PYTHONPATH", "")))
    result = subprocess.run(
        [sys.executable, "-B", "-c", program, base, str(year), json.dumps(NIL_OUTPUTS)],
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
                    "welsh_ctr_equitable_life_capital": savings,
                }
                for person in people
            ],
            cash,
            claim_pc,
        )
        for location, people, cash, claim_pc in cases
    ]
    simulation = Simulation(situation=situation(year, cases + explicit_nil))
    base = os.getenv("POLICYENGINE_UK_PART_2_BASE")
    expected = base_values(base, situation(year, cases), year) if base else {}
    for variable in NIL_OUTPUTS:
        values = simulation.calculate(variable, year)
        omitted, supplied_nil = np.split(values, 2)
        np.testing.assert_array_equal(omitted, supplied_nil, err_msg=variable)
        if base:
            np.testing.assert_array_equal(omitted, expected[variable], err_msg=variable)


@PROPERTY_SETTINGS
@given(YEARS, UNCOUNTED_SOURCES, MONEY, MONEY, MONEY, MONEY)
@example(2026, "other_investment_income", 3_000, 1_000, 0, 3_000)
def test_part_2_income_counts_once_and_respects_reported_sources(
    year, source, reported, pension, requested, private_tag
):
    ages_and_income = [
        pensioner(private_pension_income=pension, **{source: reported}),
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
    # The part attributed to private pension already enters the base total.
    expected = min(requested, reported)
    for variable in INCOME_TESTS:
        before, after = np.split(simulation.calculate(variable, year), 2)
        change = after - before
        np.testing.assert_array_equal(change, expected, err_msg=variable)
        assert np.all(change <= requested + private_tag)


@PROPERTY_SETTINGS
@given(
    YEARS,
    UNCOUNTED_SOURCES,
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
    # Up to and including £10,000, HB and CTR add none of the receipt and
    # remove the tagged part of the private pension. Pension Credit adds the
    # newly counted receipt and keeps the full reported private pension.
    # The child's capital and income contribute to none of the three tests.
    for variable, expected in (
        (PC_INCOME, receipt),
        (HB_INCOME, -min(pension, private_tag)),
        (CTR_INCOME, -min(pension, private_tag)),
    ):
        before, after = np.split(simulation.calculate(variable, year), 2)
        np.testing.assert_array_equal(after - before, expected, err_msg=variable)


@PROPERTY_SETTINGS
@given(YEARS, UNCOUNTED_SOURCES, MONEY, MONEY, MONEY, MONEY, st.booleans())
def test_part_2_income_is_monotone_at_fixed_private_attribution(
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
    for variable in INCOME_TESTS:
        before, after = np.split(simulation.calculate(variable, year), 2)
        assert np.all(after >= before), variable
        assert np.all(after - before <= increase), variable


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
    # Scotland reg 25 use the assessed capital. In the first group the
    # model infers £8,000 + £9,000 = £17,000, so the £16,000 limit bars the
    # awards. In the second the £8,000 report supplies the assessment.
    # Council Tax Reduction then pays £2,000 − 0.2 × (£13,984.216 − £13,312).
    np.testing.assert_array_equal(
        simulation.calculate("housing_benefit_eligible", year),
        np.repeat([False, True, True], country_count),
    )
    np.testing.assert_allclose(
        simulation.calculate("simulated_council_tax_reduction_benunit", year),
        np.repeat([0, 1_865.5568, 2_000], country_count),
        atol=0.01,
    )
