"""UC Regulations 55(5) and 57, payroll beside other earnings."""

import pytest

from policyengine_uk import Simulation


def test_payroll_and_casual_work():
    # Monthly Class 1 at 8% of (£1,300 - £1,048), SI 2001/1004 reg 11.
    # Supply the actual deduction to isolate PAYE from the annual NI estimate.
    ni = 12 * 20.16
    people, units, households, expected = {}, {}, {}, []
    for i, jobs in enumerate((0, 0.01, 999.99, 1000, 1000.01, 1000.08, 1500)):
        name = f"worker{i}"
        facts = dict(
            age=35,
            employment_income=15600,
            employment_income_tax_paid=900,
            miscellaneous_income=jobs,
            income_not_otherwise_charged=jobs,
            uc_national_insurance_on_earnings=ni,
        )
        people[name] = {k: {2026: v} for k, v in facts.items()}
        units[f"unit{i}"] = {"members": [name]}
        households[f"home{i}"] = {"members": [name], "region": {2026: "WALES"}}
        # Reg 55(5)(b) deducts the £900 actually paid on either side
        # of the trading allowance, with no extra tax on odd jobs.
        expected.append(15600 + jobs - 900 - ni)
    sim = Simulation(
        situation=dict(people=people, benunits=units, households=households)
    )
    net = sim.calculate("uc_individual_earned_income_before_mif", 2026)
    assert net.tolist() == pytest.approx(expected, abs=0.001)


def test_scottish_council_tax_reduction_adds_back_no_tax():
    # Ordinary Scottish PAYE on the pay, and casual work without a breakdown.
    cases = [(18_000, 1_046.33, 3_000), (21_000, 1_646.33, 1_500)]
    people, units, homes, expected = {}, {}, {}, []
    for i, (pay, paid, casual) in enumerate(cases):
        members = [f"parent{i}", f"younger{i}", f"older{i}"]
        facts = dict(
            age=35,
            employment_income=pay,
            employment_income_tax_paid=paid,
            miscellaneous_income=casual,
        )
        people[members[0]] = {k: {2026: v} for k, v in facts.items()}
        people[members[1]] = {"age": {2026: 5}}
        people[members[2]] = {"age": {2026: 8}}
        units[f"family{i}"] = {
            "members": members,
            "would_claim_uc": {2026: True},
            "uc_deduction_rate": {2026: 0},
        }
        homes[f"home{i}"] = {
            "members": members,
            "region": {2026: "SCOTLAND"},
            "tenure_type": {2026: "OWNED_OUTRIGHT"},
            "council_tax": {2026: 2_000},
            "savings": {2026: 0},
        }
        # SSI 2021/249 reg 49(6)(b) takes the tax deducted from the pay off,
        # as UC Regulations reg 55(5)(b) does. Nothing comes off casual work.
        earnings = pay + casual - paid - 0.08 * (pay - 12_570)
        credit = 12 * (424.90 + 2 * 303.94) - 0.55 * (earnings - 8_520)
        # Both child elements exceed the award, so all of it counts, less
        # £25 a week of earnings. Applicable amount 95.55 + 2 x 109.85.
        excess = earnings + credit - 52 * (25 + 95.55 + 2 * 109.85)
        expected.append((credit, 2_000 - 0.2 * excess))
    sim = Simulation(situation=dict(people=people, benunits=units, households=homes))
    assert sim.calculate("universal_credit", 2026).tolist() == pytest.approx(
        [credit for credit, _ in expected], abs=0.001
    )
    reduction = sim.calculate("council_tax_reduction_benunit", 2026).tolist()
    assert reduction == pytest.approx([award for _, award in expected], abs=0.001)
    assert reduction == pytest.approx([365.9937, 306.5937], abs=0.001)


def test_trade_and_partner_keep_their_own_deductions():
    worker = dict(
        age=35,
        employment_income=15600,
        employment_income_tax_paid=900,
        miscellaneous_income=1500,
        self_employment_income=2000,
        self_employment_gross_receipts=3000,
        uc_national_insurance_on_earnings=241.92,
    )
    partner = dict(age=34, employment_income_tax_paid=-1, miscellaneous_income=0)
    people, units, homes = {}, {}, {}
    for i, pair in enumerate(((worker, partner), (partner, worker))):
        names = [f"p{i}a", f"p{i}b"]
        for name, facts in zip(names, pair):
            people[name] = {key: {2026: value} for key, value in facts.items()}
        units[f"b{i}"] = {"members": names, "is_married": {2026: True}}
        homes[f"h{i}"] = {"members": names, "region": {2026: "LONDON"}}
    sim = Simulation(situation=dict(people=people, benunits=units, households=homes))
    # £1,000 trade expenses exhaust the allowance. Reg 57 deducts the
    # £400 on profits separately from the £900 paid under reg 55(5)(b).
    net = 15600 + 1500 + 2000 - 900 - 400 - 241.92
    assert sim.calculate("uc_income_tax_on_trade", 2026).tolist() == pytest.approx(
        [400, 0, 0, 400], abs=0.001
    )
    earnings = sim.calculate("uc_individual_earned_income_before_mif", 2026)
    assert earnings.tolist() == pytest.approx([net, 0, 0, net], abs=0.001)


def test_payroll_as_entered_in_all_four_nations():
    people, units, homes = {}, {}, {}
    for region in ("LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND"):
        for report in (706, 0, -1, None):
            name = f"worker{len(people)}"
            facts = dict(
                age=35,
                employment_income=15600,
                miscellaneous_income=1620,
                miscellaneous_income_from_royalties=120,
                miscellaneous_income_from_trusts=0,
                income_not_otherwise_charged=1500,
                uc_national_insurance_on_earnings=241.92,
            )
            if report is not None:
                facts["employment_income_tax_paid"] = report
            people[name] = {k: {2026: v} for k, v in facts.items()}
            units[name] = {"members": [name]}
            homes[name] = {"members": [name], "region": {2026: region}}
    sim = Simulation(situation=dict(people=people, benunits=units, households=homes))
    # Reg 55: (£15,600 + £1,500 - £241.92 - payroll) / 12.
    # Reg 66 excludes the £120 royalties from earnings.
    monthly = sim.calculate("uc_individual_earned_income_before_mif", 2026) / 12
    assert monthly[::4].tolist() == pytest.approx([16152.0800 / 12] * 4, abs=0.001)
    assert monthly[1::4].tolist() == pytest.approx([16858.0800 / 12] * 4, abs=0.001)
    assert (monthly[2::4] == monthly[3::4]).all()
