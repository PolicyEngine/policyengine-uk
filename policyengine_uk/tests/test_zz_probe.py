import pytest
from policyengine_uk import Simulation
from policyengine_uk.tests.test_universal_credit_claim_or_tax_free_childcare import simulate as sim_, SCOTLAND_2022 as S, SCOTLAND_2026 as S6, CHOICE as C
import traceback
def test_sides(monkeypatch):
    L = []; si = Simulation.set_input
    def rec(s, name, period, value):
        if name == C: L.append(f"{s.branch_name} parent {getattr(getattr(s, 'parent_branch', None), 'branch_name', None)} n={len(value)} v={list(map(int, value))} from " + " < ".join(f"{f.name}@{f.filename.split('/')[-1]}:{f.lineno}" for f in traceback.extract_stack()[-9:-1][::-1] if "policyengine" in f.filename))
        return si(s, name, period, value)
    monkeypatch.setattr(Simulation, "set_input", rec)
    from policyengine_uk.tests.test_universal_credit_claim_or_tax_free_childcare import parent, child
    homes = [[parent(30_000), child(6, 20160901, 0)], S, S]
    sim_(2022, [("SCOTLAND", [(x, {})]) for x in homes], [C]); L.append("---- net")
    sim_(2022, [("SCOTLAND", [(x, {})]) for x in homes], ["household_net_income"])
    monkeypatch.undo()
    from policyengine_uk.tests.test_universal_credit_claim_or_tax_free_childcare import one
    st = parent(14_000, childcare_grant_full_time_student=True, childcare_grant_student_finance_eligible=True)
    for sp, extra in ((5_200, {}), (3_650, dict(dla_sc_category="MIDDLE"))):
        for u in ({}, dict(uc_childcare_element=0), dict(would_claim_uc_childcare=False), dict(uc_childcare_element=0, would_claim_tfc=False)):
            L.append(f"grant {sp} {extra} {u}: " + str(one(2026, "LONDON", [st, child(13, 20130505, sp, **extra)], ["childcare_grant", "tax_free_childcare", "universal_credit", "household_net_income"], would_claim_uc=False, **u)))
    pytest.fail("\n".join(x[i:i + 390] for x in L for i in range(0, len(x), 390)), pytrace=False)
