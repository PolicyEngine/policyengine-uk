"""Scottish Council Tax Reduction beside student income in the year of a 16th birthday."""

import numpy as np

from policyengine_uk import Simulation

YEAR = 2026


def scottish_parents(cases, **entered):
    people, units, homes = {}, {}, {}
    for i, case in enumerate(cases):
        parent, pupil = f"parent{i}", f"pupil{i}"
        people[parent] = {
            "age": {YEAR: case["age"]},
            "employment_income": {YEAR: case["pay"]},
            "private_pension_income": {YEAR: case["pension"]},
            "student_loan_counted_for_benefits": {YEAR: case["loan"]},
            "uc_student_income_assessment_periods": {YEAR: case["periods"]},
        }
        people[pupil] = {
            "age": {YEAR: 16},
            "current_education": {YEAR: "UPPER_SECONDARY"},
            "childcare_expenses": {YEAR: case["childcare"]},
        }
        members = [parent, pupil]
        if case.get("sibling"):
            members.append(f"sibling{i}")
            people[members[-1]] = {"age": {YEAR: 12}}
        units[f"unit{i}"] = {
            "members": members,
            "would_claim_uc": {YEAR: True},
            "uc_has_deduction": {YEAR: False},
            "would_claim_council_tax_reduction": {YEAR: True},
            **{name: {YEAR: amount} for name, amount in entered.items()},
        }
        homes[f"home{i}"] = {
            "members": members,
            "region": {YEAR: "SCOTLAND"},
            "council_tax": {YEAR: case["council_tax"]},
        }
    return Simulation(
        situation={"people": people, "benunits": units, "households": homes}
    )


PENSIONER_PAY = dict(age=57, pay=7200, pension=5100, childcare=120, council_tax=1500)


def test_each_part_counts_its_own_awards():
    sim = scottish_parents(
        [
            dict(PENSIONER_PAY, loan=4500, periods=9),
            dict(PENSIONER_PAY, loan=2400, periods=5),
            dict(PENSIONER_PAY, loan=4050, periods=5, sibling=True),
            dict(
                age=35,
                pay=12000,
                pension=0,
                loan=4050,
                periods=5,
                childcare=60,
                council_tax=2000,
            ),
        ]
    )
    # SSI 2021/249 reg 57(2)(d): in each period the child and childcare
    # elements count, or the award if lower. The course starts in October.
    # First home: a month's award is £424.90 + £351.88 + £8.50 - £425, then
    # £351.78 from September. Student income of £4,500 / 9 - £110 = £390 ends
    # it except in July, August and September.
    np.testing.assert_allclose(
        sim.calculate("universal_credit", YEAR),
        [
            2 * 360.28 + 351.78,
            5 * 360.28 + 2 * 351.78,
            5 * 664.22 + 2 * 655.72,
            5 * 621.53 + 2 * 617.28,
        ],
        atol=0.001,
        rtol=0,
    )
    # Before the Universal Credit, pay less £1,300, pension and student income.
    income = np.array([14510, 12850, 14500, 14200])
    applicable = 52 * (95.55 + 109.85 * np.array([1, 1, 2, 1]))
    early = np.array([2 * 360.28, 5 * 360.28, 5 * 664.22, 5 * (351.88 + 4.25)]) * (
        12 / 5
    )
    late = np.array([351.78, 2 * 351.78, 2 * 655.72, 2 * 351.88]) * (12 / 7)
    # The third home's limit: both child elements, and £8.50 to August.
    early[2] = 5 * min(664.22, 351.88 + 303.94 + 8.50) * 12 / 5
    # Reg 78(3): charges by the week, in the 124.8 weeks' share to August.
    # The sibling keeps the third home's charges on the year.
    charges = np.array([0.96 * 124.8, 0.96 * 124.8, 2.31 * 52, 0.48 * 124.8])
    council_tax = np.array([1500, 1500, 1500, 2000])
    before = council_tax - 0.2 * (income + early - charges - applicable)
    after = council_tax - 0.2 * (income + late - applicable)
    expected = (5 * before + 7 * after) / 12
    np.testing.assert_allclose(
        expected, [529.676, 575.152, 962.102, 804.27], atol=0.001, rtol=0
    )
    np.testing.assert_allclose(
        sim.calculate("council_tax_reduction", YEAR), expected, atol=0.001, rtol=0
    )


def test_an_entered_cap_reduction_stays_the_amount_entered():
    sim = scottish_parents(
        [dict(PENSIONER_PAY, loan=2400, periods=5)], uc_benefit_cap_reduction=600
    )
    # Five periods of £360.28 and two of £351.78, less the £600 entered.
    np.testing.assert_allclose(
        sim.calculate("universal_credit", YEAR), [2504.96 - 600], atol=0.001, rtol=0
    )
