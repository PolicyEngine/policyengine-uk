"""Throwaway: marginal rates and reforms beside entered payroll deductions."""
import pytest
from policyengine_uk import Simulation, CountryTaxBenefitSystem

P60, FILED = "student_loan_payroll_deductions", "files_tax_return"
NEW = P60 in CountryTaxBenefitSystem().variables
REFORM = {"gov.hmrc.student_loans.thresholds.plan_2": {"2025-01-01.2030-12-31": 35000}}
CASES = {
    "one job 40,000": (dict(employment_income=40000), 1032),
    "bonus 33,000": (dict(employment_income=33000), 446),
    "one job 60,000": (dict(employment_income=60000), 2832),
    "job 40,000 profit 5,000": (dict(employment_income=40000, self_employment_income=5000), 1032),
    "chapter 10 60,000, pension 20,000": (dict(employment_income=60000, personal_pension_contributions=20000, owned_company_intermediary_earnings_chapter="CHAPTER_10"), 2376),
}


def one(inputs, **kw):
    person = {"age": 38, "student_loan_plan": "PLAN_2", **inputs}
    return Simulation(situation={"people": {"a": {k: {2025: v} for k, v in person.items()}}, "benunits": {"b": {"members": ["a"]}}, "households": {"h": {"members": ["a"], "region": {2025: "LONDON"}}}}, **kw)


def test_marginal():
    out = []
    for label, (inputs, paid) in CASES.items():
        for entry in ({}, {P60: paid}) if NEW else ({},):
            s = one({**inputs, **entry})
            get = lambda n: round(float(s.calculate(n, 2025)[0]), 4)
            more = one({**inputs, **entry, "employment_income": inputs["employment_income"] + 10000})
            r = one({**inputs, **entry}, reform=REFORM)
            out.append(f"@M {label} {'entered' if entry else 'none'}: due {get('student_loan_repayment')} mtr {get('marginal_tax_rate')} employer mtr {get('marginal_tax_rate_wrt_employer_cost')} net {get('household_net_income')} | 10,000 more pay {more.calculate('student_loan_repayment', 2025)[0]:.2f} | threshold 35,000 {r.calculate('student_loan_repayment', 2025)[0]:.2f}")
    pytest.fail("\n".join(out), pytrace=False)
