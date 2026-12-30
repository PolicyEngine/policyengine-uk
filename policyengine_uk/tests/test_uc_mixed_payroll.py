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
        # The job has used the personal allowance. Only the excess over
        # the trading allowance bears additional basic-rate tax.
        expected.append(15600 + jobs - 900 - ni - 0.2 * max(0, jobs - 1000))
    sim = Simulation(
        situation=dict(people=people, benunits=units, households=households)
    )
    net = sim.calculate("uc_individual_earned_income_before_mif", 2026)
    assert net.tolist() == pytest.approx(expected, abs=0.01)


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
    # £400 on profits separately from PAYE and £300 on other earnings.
    net = 15600 + 1500 + 2000 - 900 - 300 - 400 - 241.92
    assert sim.calculate("uc_income_tax_on_trade", 2026).tolist() == pytest.approx(
        [400, 0, 0, 400], abs=0.01
    )
    earnings = sim.calculate("uc_individual_earned_income_before_mif", 2026)
    assert earnings.tolist() == pytest.approx([net, 0, 0, net], abs=0.01)
