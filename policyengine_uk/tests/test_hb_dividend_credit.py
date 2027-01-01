import pytest
from test_payroll_report_with_other_income import amount, council_tenant


def test_pensioner_with_payroll_tax_and_trust_dividends():
    sim = council_tenant(
        year=2015,
        age=70,
        benunit={"would_claim_pc": False},
        employment_income=8_000,
        employment_income_tax_paid=880,
        state_pension=7_000,
        dividend_income=4_500,
        part_2_capital_income=4_500,
        part_2_capital_value=60_000,
    )
    # SI 2006/214 reg 33(12). £19,500 less £880 and £5 x 52.
    # The credit covers £500 of tax. Compare annual income divided by 12
    # for precision, then check the annual Housing Benefit award.
    income = amount(sim, "housing_benefit_applicable_income", 2015)
    assert income / 12 == pytest.approx(18_360 / 12, abs=0.001)
    # £10,400 less 65% of (£18,360 - £166.05 x 52).
    assert amount(sim, "housing_benefit", 2015) == pytest.approx(4_078.4900, abs=0.001)
