import numpy as np, pytest
from policyengine_uk.tests import test_tax_free_childcare_dates as d
def test_p(monkeypatch):
    keep=[]; real=d.Simulation
    monkeypatch.setattr(d,"Simulation",lambda **k:(keep.append(real(**k)),keep[-1])[1])
    a,b=d.drawn_families(2017,4),d.drawn_families(2017,None); rows=np.flatnonzero((a!=b).any(axis=1)); s=keep[1]
    out=[f"{r} four {a[r]} none {b[r]}" for r in rows]
    names=["childcare_grant_eligible","childcare_grant_award_balance","childcare_grant_household_income","childcare_grant_student_finance_eligible","childcare_grant_full_time_student","would_claim_childcare_grant","childcare_grant_uses_qualifying_provider","childcare_grant_child_eligible","childcare_grant_eligible_children","age","childcare_expenses","tax_free_childcare_child_share_of_year","uc_childcare_element","WTC_childcare_element","childcare_grant_assessed_dependants_income","is_disabled_for_benefits","dla","pip"]
    fam=np.asarray(s.calculate("person_benunit_id",2017)); ids=np.asarray(s.calculate("benunit_id",2017))
    for r in rows:
        for n in names:
            v=np.asarray(s.calculate(n,2017)); out.append(f"  {r} {n} "+str(v[fam==ids[r]] if len(v)==len(fam) else v[r]))
    p=s.tax_benefit_system.parameters(2017).gov.dfe.childcare_grant; out.append(str((p.income_limit.one_child,p.coverage_rate,p.weekly_maximum.one_child,p.eligible_child.max_age.standard)))
    pytest.fail("\n".join(out),pytrace=False)
