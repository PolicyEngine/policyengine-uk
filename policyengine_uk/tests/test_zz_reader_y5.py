import numpy as np, pytest
from policyengine_uk.tests.test_zz_reader_y4 import pair, NEW
@pytest.mark.parametrize("y,h", [(2018, 54), (2020, 26), (2021, 30), (2022, 35), (2023, 50)])
def test_who(y, h):
    from policyengine_uk.variables.gov.gov_spending import GOV_SPENDING_VARIABLES as G
    s = pair(y, 9000 + y); m = lambda a, v: np.asarray(s[a].calculate(v, y, map_to="household"), float)[h]
    names = [v for v in dict.fromkeys(list(G) + ["household_benefits", "household_tax", "income_tax", "national_insurance", "employment_benefits", "extended_childcare_entitlement", "tax_free_childcare", "child_benefit", "child_benefit_less_tax_charge", "student_loan_repayments", "council_tax_less_benefit"]) if v in s["facts"].tax_benefit_system.variables]
    o = []
    for v in names:
        d = m("facts", v) - m("none", v)
        if abs(d) > .5: o.append(f"{v} {d:.2f}")
    p = [k for k in s["facts"].get_variable_population("age").ids if str(k).startswith((f"p{h}_",))]
    pytest.fail(f"\n{y} h{h} wages {m('none','employment_income'):.0f}: " + ", ".join(o), pytrace=False)
