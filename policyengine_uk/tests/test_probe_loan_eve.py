import numpy as np, pytest
from policyengine_uk import Simulation
P = "gov.hmrc.student_loans.interest_rates"
def people(pays, y):
    n = len(pays)
    return {"people": {f"p{i}": {"age": {y: 30}, "employment_income": {y: float(v)}} for i, v in enumerate(pays)},
      "benunits": {f"b{i}": {"members": [f"p{i}"]} for i in range(n)},
      "households": {f"h{i}": {"members": [f"p{i}"]} for i in range(n)}}
def test_why():
    from policyengine_uk.utils.student_loans import student_loan_income
    y = 2031
    t = 30713.12381902827
    pays = [0, t, float(np.nextafter(np.float32(t), np.float32(np.inf))), t + 0.01, 100000]
    for ref in ({}, {f"{P}.rpi_to_march": {str(y): 0.07}}, {f"{P}.plan_2.additional_rate": {str(y): 0}}, {f"{P}.plan_2_and_postgraduate_cap": {str(y): 0.06}},
        {f"{P}.rpi_to_march": {str(y): 0.07}, f"{P}.plan_2.additional_rate": {str(y): 0}, f"{P}.plan_2_and_postgraduate_cap": {str(y): 0.06}}):
        s = Simulation(situation=people(pays, y), reform=ref)
        p = s.tax_benefit_system.parameters
        print("WHY", list(ref.items()), repr(p(y).gov.hmrc.student_loans.thresholds.plan_2), repr(p(f"{y}-01-01").gov.hmrc.student_loans.thresholds.plan_2), repr(p.gov.hmrc.student_loans.thresholds.plan_2(f"{y}-04-30")))
        print("  inc", [repr(float(x)) for x in s.calculate("net_income", y)], s.calculate("plan_2_interest_rate", y), p.gov.hmrc.student_loans.interest_rates.plan_2_and_postgraduate_cap(f"{y}-10-06"))
    assert 0
@pytest.mark.parametrize("y", range(2015, 2036))
def test_print_baseline(y):
    s = Simulation(situation=people([20000, 28750, 35000, 40000, 45000, 100000], y))
    print("BASE", y, *[repr(float(v)) for pl in ["plan_1", "plan_2", "plan_4", "plan_5", "postgraduate"] for v in np.unique(s.calculate(f"{pl}_interest_rate", y))])
    assert 0
