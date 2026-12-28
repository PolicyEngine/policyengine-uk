import numpy as np, pytest
from policyengine_uk import Simulation
def test_p():
    out = []
    for y, sp, pp, w, r in ((2028, 9499.85, 3197.37, 0, "LONDON"), (2027, 9499.85, 3197.37, 0, "LONDON"), (2026, 9499.85, 3197.37, 0, "LONDON"), (2028, 9499.85, 4500, 0, "LONDON"), (2028, 6022.01, 4783.97, 2382.88, "WALES")):
        s = Simulation(situation=dict(people={"p": {"age": {y: 78}, "state_pension": {y: sp}, "private_pension_income": {y: pp}, "employment_income": {y: w}}}, benunits={"b": {"members": ["p"]}}, households={"h": {"members": ["p"], "region": {y: r}}}))
        out.append(f"{y} {sp + pp + w:.2f} " + " ".join(f"{v}={np.asarray(s.calculate(v, y), float).round(2).tolist()}" for v in ("total_income", "net_income", "adjusted_net_income", "personal_allowance", "allowances", "earned_taxable_income", "income_tax_pre_charges", "income_tax_reductions", "taxable_pension_income", "taxable_social_security_income", "state_pension", "taxable_employment_income", "income_tax", "age")))
    p = Simulation(situation=dict(people={"p": {}})).tax_benefit_system.parameters
    out.append("haircut " + str([p(f"{y}-06-01").gov.contrib.behavioral_responses.salary_sacrifice_broad_base_haircut_rate for y in (2028, 2029, 2030)]))
    for y in (2027, 2028, 2030): out.append(f"scot {y} {list(p(f'{y}-06-01').gov.hmrc.income_tax.rates.scotland.rates.thresholds)}")
    pytest.fail("PROBE@@" + "@@".join(out), pytrace=False)
