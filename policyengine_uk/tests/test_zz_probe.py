import pytest
from policyengine_uk.tests.test_low_earners_pension_payment import worker, simulate, PAYMENT

def test_show():
    out = []
    for contributions in (41_887.60, 0):
        p = worker(41_887.61, contributions, age=68, employer_pension_contributions=38_112.40 + 41_887.60 - contributions, state_pension_reported=8_382.40)
        s = simulate(2026, [p])
        for n in (PAYMENT, "net_income", "adjusted_net_income", "personal_allowance", "allowances", "income_tax_pre_charges", "pension_tax_allowance", "personal_pension_contributions_tax", "pension_annual_allowance_chargeable_amount", "income_tax"):
            out.append((contributions, n, float(s.calculate(n, 2026)[0])))
    pytest.fail("\n".join(map(str, out)))
