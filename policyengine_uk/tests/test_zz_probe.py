"""Throwaway: figures for the description."""
import time
import numpy as np, pytest
from policyengine_uk import Simulation
from policyengine_uk.tests.test_universal_credit_claim_or_tax_free_childcare import *
from policyengine_uk.tests.test_universal_credit_claim_or_tax_free_childcare import simulate, parent, child, SCOTLAND_2022, SCOTLAND_2026, CHOICE
V = ["household_net_income", "hbai_household_net_income", "universal_credit", "tax_free_childcare", "childcare_grant", "scottish_child_payment", "cost_of_living_means_tested_payment", "winter_heating_payment", "warm_home_discount", "council_tax_benefit", CHOICE]
def show(L, tag, year, homes):
    out = [simulate(year, homes, V, choice=c) for c in (None, False, True)]
    for h in range(len(homes)):
        L.append(f"{tag} {h}: " + " | ".join(n + " " + " ".join(f"{v.split('_')[0][:5]}{v.split('_')[1][:4] if '_' in v else ''}={r[v][h]:.2f}" for v in V if abs(r[v][h]) > .001) for n, r in zip(("chosen", "claim", "top-up"), out)))
def test_probe():
    L = []
    show(L, "S22", 2022, [("SCOTLAND", [(SCOTLAND_2022, {})])]); show(L, "S26", 2026, [("SCOTLAND", [(SCOTLAND_2026, {})])])
    show(L, "L22", 2022, [("LONDON", [([parent(x), child(13, 20090505, 10_000, dla_sc_category="MIDDLE")], {})]) for x in (41_000, 42_000, 43_000)])
    show(L, "L23", 2023, [("LONDON", [([parent(x), child(13, 20100505, 10_000, dla_sc_category="MIDDLE")], {})]) for x in (41_000, 43_000, 45_000)])
    st = dict(childcare_grant_full_time_student=True, childcare_grant_student_finance_eligible=True)
    show(L, "ST23", 2023, [("LONDON", [([parent(16_500, **st), child(13, 20100505, 20_000, dla_sc_category="MIDDLE")], dict(would_claim_uc_childcare=False))])])
    show(L, "ST26none", 2026, [("LONDON", [([parent(14_000, **st), child(13, 20130505, 3_650, dla_sc_category="MIDDLE")], u)]) for u in (dict(would_claim_uc=False, uc_childcare_element=0), dict(would_claim_uc=False), dict(would_claim_uc=False, would_claim_uc_childcare=False))])
    show(L, "WHD26", 2026, [("LONDON", [([parent(x), child(13, 20130505, 10_000, dla_sc_category="MIDDLE")], {})]) for x in (46_500, 46_800, 47_000, 47_200, 47_500)])
    import inspect
    big = [("LONDON" if i % 3 else "SCOTLAND", [([parent(12_000 + 37 * i), child(6, 20160901, 1_000 + 7 * i)], {})]) for i in range(1500)]
    for c in (None, False):
        t = time.time(); r = simulate(2022, big, ["household_net_income"], choice=c); L.append(f"1500 homes choice={c}: {time.time() - t:.1f} s")
    pytest.fail("\n".join(x[i:i + 390] for x in L for i in range(0, len(x), 390)), pytrace=False)
