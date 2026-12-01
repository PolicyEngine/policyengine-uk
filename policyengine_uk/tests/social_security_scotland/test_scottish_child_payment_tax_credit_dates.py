import pytest

from policyengine_uk.system import system


@pytest.mark.parametrize("credit", ["child_tax_credit", "working_tax_credit"])
@pytest.mark.parametrize(
    "day,qualifies,active",
    [
        ("2025-04-05", True, True),
        ("2025-04-06", True, False),
        ("2025-06-22", True, False),
        ("2025-06-23", False, False),
    ],
)
def test_tax_credit_qualification_and_award_closure_dates(
    day, qualifies, active, credit
):
    # SSI 2025/195 regs. 1, 5 and 13 remove the qualifying routes on
    # 23 June, with a saving for earlier periods. HMRC closed ongoing
    # awards at the end of 5 April.
    # https://www.legislation.gov.uk/ssi/2025/195/made
    # https://www.gov.uk/tax-credits-have-ended
    gov = system.parameters.baseline(day).gov
    qualifying_benefits = (
        gov.social_security_scotland.scottish_child_payment.qualifying_benefits
    )
    assert getattr(qualifying_benefits, credit) is qualifies
    assert gov.dwp.tax_credits.active is active
