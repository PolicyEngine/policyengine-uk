import numpy as np, pytest
from policyengine_uk import Simulation
from policyengine_uk.variables.gov.hmrc.tax_free_childcare import _top_up as t
def test_dbg():
    o=[]
    s=Simulation(situation=dict(people={"p":dict(age={2026:39},is_parent={2026:True},is_claimant_or_partner={2026:True},employment_income={2026:60000}),"c":dict(age={2026:13},dla_sc_category={2026:"MIDDLE"},childcare_expenses={2026:6000},is_parent={2026:False},is_claimant_or_partner={2026:False})},benunits={"b":dict(members=["p","c"],would_claim_uc={2026:False})},households={"h":dict(members=["p","c"],region={2026:"LONDON"})}))
    o.append(str({v:s.calculate(v,2026).tolist() for v in ("dla","dla_sc","dla_m","pip","tax_free_childcare_child_share_of_year","tax_free_childcare")}))
    p=s.populations["person"]; par=s.tax_benefit_system.parameters
    from policyengine_core.periods import period
    P=period("2026"); o.append(str(t._weekly_rates(par(P).gov))); o.append(str(t.is_paid_disability_benefit_all_year(p,P,par))); o.append(str(par(P).gov.hmrc.tax_free_childcare.disabled_child_benefits))
    o.append(str(t._is_a_years_pay(s.calculate("dla_sc",2026),t._weekly_rates(par(P).gov)["dla"]["dla_sc"]))+str(t.WEEKS_IN_YEAR))
    pytest.fail("\n".join(o),pytrace=False)
