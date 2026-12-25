"""Tax on excluded receipts must not reduce the income assessed (#3111)."""

import pytest

from policyengine_uk import Simulation
from policyengine_uk.tests.test_part_2_capital_income_properties import (
    CTR_INCOME as CTR,
    HB_INCOME as HB,
    PC_INCOME as PC,
    NI_LOCATION,
    situation,
)

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
IS = "income_support_applicable_income"
MERTON = ("LONDON", "MERTON")
GLASGOW = ("SCOTLAND", "GLASGOW_CITY")
OXFORD = ("SOUTH_EAST", "OXFORD")


def trust(amount):
    return dict(
        miscellaneous_income=amount,
        part_2_capital_income=amount,
        part_2_capital_value=5000,
    )


def household(location, *people, year=2026, lodger=False, uc=0):
    data = situation(year, [(location, people, 0, False)], rent=9000)
    unit = data["benunits"]["b0"]
    unit["universal_credit"] = {year: uc}
    unit["would_claim_uc"] = {year: bool(uc)}
    if lodger:
        unit["is_married"] = {year: False}
        data["people"]["p0_0"]["is_household_head"] = {year: True}
        data["people"]["son"] = {
            "age": {year: 30},
            "rent_paid_as_lodger": {year: 9500},
            "householder_relationship": {year: "CLOSE_RELATIVE"},
        }
        data["benunits"]["son_unit"] = {"members": ["son"]}
        data["households"]["h0"]["members"] = [*unit["members"], "son"]
    return Simulation(situation=data)


def test_trust_income_does_not_lower_income():
    for amount in (0, 2000):
        sim = household(
            MERTON, dict(age=60, private_pension_income=12570, **trust(amount))
        )
        for name in (IS, HB, CTR):
            assert sim.calculate(name, 2026)[0] == pytest.approx(12570, abs=0.005)


@pytest.mark.parametrize("amount", [0, 500])
def test_widowed_parent(amount):
    sim = household(
        MERTON,
        dict(age=60, private_pension_income=12570, widowed_parents_allowance=amount),
        dict(age=10),
    )
    # Merton excludes Child Benefit from the assessment.
    for name in (IS, HB, CTR):
        assert sim.calculate(name, 2026)[0] == pytest.approx(12570, abs=0.005)


@pytest.mark.parametrize("amount", [0, 500])
def test_supplement(amount):
    sim = household(
        GLASGOW, dict(age=72, state_pension=12570, scottish_carer_supplement=amount)
    )
    for name in (HB, PC):
        assert sim.calculate(name, 2026)[0] == pytest.approx(12570, abs=0.005)


@pytest.mark.parametrize("amount", [0, 2000])
def test_lodger(amount):
    sim = household(
        MERTON,
        dict(age=60, private_pension_income=10570, **trust(amount)),
        dict(age=61, private_pension_income=15000),
        lodger=True,
    )
    assert sim.calculate(HB, 2026)[0] == pytest.approx(25084, abs=0.005)


@pytest.mark.parametrize("amount", [0, 1000])
def test_marriage_allowance(amount):
    sim = household(
        MERTON,
        dict(age=60, employment_income=900, property_income=13000),
        dict(age=61, private_pension_income=11950, **trust(amount)),
    )
    assert sim.calculate(HB, 2026)[0] == pytest.approx(12274, abs=0.005)


@pytest.mark.parametrize("amount", [0, 2000])
def test_payroll(amount):
    sim = household(
        OXFORD,
        dict(age=60, employment_income=16000, employment_income_tax_paid=500),
        dict(age=61, private_pension_income=12000, **trust(amount)),
        year=2025,
        uc=400,
    )
    assert sim.calculate(CTR, 2025)[0] == pytest.approx(27487.60, abs=0.005)


@pytest.mark.parametrize("amount", [0, 1000])
@pytest.mark.parametrize("extra", [0, 2])
def test_belfast(amount, extra):
    sim = household(
        NI_LOCATION,
        dict(age=72, state_pension=11310, employment_income=260, **trust(amount)),
        dict(
            age=72,
            state_pension=13569,
            employment_income=500,
            miscellaneous_income=extra,
        ),
    )
    assert sim.calculate(HB, 2026)[0] == pytest.approx(
        25019.20 + 0.8 * extra, abs=0.005
    )


def test_extra_pound_of_disregarded_income():
    # Run all pairs together. At working age Scottish and Welsh councils
    # count miscellaneous receipts on their separate route. Pension Credit
    # counts the trust unless a separate disregard is reported.
    cases = []
    comparisons = []
    for location in (MERTON, ("WALES", "CARDIFF"), GLASGOW, NI_LOCATION):
        for age in (60, 72):
            for earnings in (0, 260, 16000):
                for source in (
                    "trust",
                    "widowed_parents_allowance",
                    "scottish_carer_supplement",
                ):
                    names = [HB, CTR, PC]
                    if source != "scottish_carer_supplement":
                        names.append(IS)
                    if age == 60 and location[0] == "WALES" and source != "trust":
                        names.append(
                            "council_tax_reduction_working_age_applicable_income"
                        )
                    if (
                        age == 60
                        and location == GLASGOW
                        and source == "scottish_carer_supplement"
                    ):
                        names.append(
                            "council_tax_reduction_working_age_applicable_income"
                        )
                    comparisons.append(
                        (len(cases), names, (location, age, earnings, source))
                    )
                    for amount in (499, 500):
                        receipt = (
                            {source: amount}
                            if source != "trust"
                            else dict(
                                **trust(amount),
                                part_2_capital_income_disregarded=amount,
                            )
                        )
                        person = dict(
                            age=age,
                            private_pension_income=12570,
                            employment_income=earnings,
                            **receipt,
                        )
                        cases.append((location, [person], 0, False))
    sim = Simulation(situation=situation(2026, cases))
    for i, names, case in comparisons:
        for name in names:
            before, after = sim.calculate(name, 2026)[i : i + 2]
            assert after == before, (case, name, before, after)


@pytest.mark.parametrize(
    "supplied",
    [
        "legacy_means_test_deducted_income_tax",
        "pension_credit_income_tax_without_earnings",
    ],
)
def test_supplying_calculated_tax(supplied):
    cases = [
        (
            NI_LOCATION,
            [
                dict(age=72, state_pension=11310, employment_income=260, **trust(1000)),
                dict(
                    age=72,
                    state_pension=13569,
                    employment_income=500,
                    miscellaneous_income=2,
                ),
            ],
            0,
            False,
        ),
        (
            MERTON,
            [
                dict(age=60, employment_income=900, property_income=13000),
                dict(age=61, private_pension_income=11950, **trust(1000)),
            ],
            0,
            False,
        ),
        (
            GLASGOW,
            [
                dict(
                    age=72,
                    private_pension_income=12570,
                    employment_income=260,
                    scottish_carer_supplement=500,
                    widowed_parents_allowance=500,
                )
            ],
            0,
            False,
        ),
    ]
    original = Simulation(situation=situation(2026, cases))
    data = situation(2026, cases)
    for person, value in zip(
        data["people"].values(), original.calculate(supplied, 2026), strict=True
    ):
        person[supplied] = {2026: float(value)}
    reported = Simulation(situation=data)
    for name in (HB, IS, PC, CTR):
        assert reported.calculate(name, 2026) == pytest.approx(
            original.calculate(name, 2026), abs=0.005
        )


def test_lower_supplied_tax_preserves_partners_deduction():
    sim = household(
        MERTON,
        dict(
            age=72,
            private_pension_income=12570,
            legacy_means_test_deducted_income_tax=0,
            **trust(2000),
        ),
        dict(
            age=72,
            private_pension_income=15570,
            legacy_means_test_deducted_income_tax=600,
        ),
    )
    # Removing the trust cannot turn the first partner's zero bill into
    # a credit against the other partner's £600 deduction.
    assert sim.calculate(HB, 2026)[0] == pytest.approx(12570 + 15570 - 600, abs=0.005)


@pytest.mark.parametrize("shared_home", [False, True])
def test_other_household_keeps_its_supplied_tax_base(shared_home):
    # The other household reports no taxable earnings. The first household's
    # trust must not cause a fresh assessment of the second one's pension.
    cases = [
        (
            MERTON,
            [
                dict(
                    age=60,
                    private_pension_income=12570,
                    earned_taxable_income=2000,
                    **trust(2000),
                )
            ],
            0,
            False,
        ),
        (
            MERTON,
            [dict(age=60, private_pension_income=14570, earned_taxable_income=0)],
            0,
            False,
        ),
    ]
    data = situation(2026, cases)
    if shared_home:
        data["households"]["h0"]["members"] = ["p0_0", "p1_0"]
        del data["households"]["h1"]
    sim = Simulation(situation=data)
    for name in (HB, IS, CTR):
        assert sim.calculate(name, 2026) == pytest.approx([12570, 14570], abs=0.005)


def test_combined_exclusions_and_partial_allowance():
    # HB and CTR count £120 of £900. IS and PC count £380, and IS also
    # counts the £500 supplement. Use an English basic-rate taxpayer.
    person = dict(
        age=60,
        private_pension_income=12570,
        widowed_parents_allowance=900,
        scottish_carer_supplement=500,
        **trust(2000),
        part_2_capital_income_disregarded=2000,
    )
    sim = household(MERTON, person)
    for name, counted in ((HB, 120), (CTR, 120), (PC, 380), (IS, 880)):
        assert sim.calculate(name, 2026)[0] == pytest.approx(
            12570 + 0.8 * counted, abs=0.005
        )
