"""Throwaway: every row of the description's table, on main and now."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from zz_homes_lib import ROOT, main_tree, run
UC, T, G, S, C, F, B, W = "universal_credit", "tax_free_childcare", "childcare_grant", "scottish_child_payment", "cost_of_living_means_tested_payment", "best_start_foods", "best_start_grant", "winter_heating_payment"
HH = ["household_net_income", UC, T, G, S, C, W, "council_tax_reduction", "warm_home_discount"]
def kid(age, born, care, **k): return dict(age=age, date_of_birth=born, childcare_expenses=care, is_parent=False, is_claimant_or_partner=False, **k)
def par(pay, **k): return dict(dict(age=39, employment_income=pay, hours_worked=1900 if pay else 0, is_parent=True, is_claimant_or_partner=True), **k)
M, P = dict(dla_sc_category="MIDDLE"), dict(pip_dl_category="STANDARD")
NO = dict(would_claim_uc=False); ST = dict(childcare_grant_full_time_student=True, childcare_grant_student_finance_eligible=True)
STI = dict(would_claim_uc=False, uc_childcare_element=0, )
R = [ # year, region, people, inputs, main, now
 # over State Pension age and at work: no National Insurance, so nothing was cut
 *[(2022, "LONDON", [par(p, age=a), par(9000), kid(13, 20090505, 16000, **M)], {}, {}, {}) for a in (68, 50) for p in range(28000 if a == 68 else 34000, 33200 if a == 68 else 38200, 200)],
]
def test_body():
    homes = [(y, dict(families=[dict(people=p, inputs=i)], inputs=dict(region=r))) for y, r, p, i, _, _ in R]
    jobs = [dict(year=y, homes=[h], household=HH, benunit=["forgoes_universal_credit_for_tax_free_childcare"], person=["ni_class_1_employee"]) for y, h in homes]
    CH = "forgoes_universal_credit_for_tax_free_childcare"
    forced = [dict(j, homes=[dict(j["homes"][0], families=[dict(j["homes"][0]["families"][0], inputs={CH: False})])]) for j in jobs]
    new, old, F = run(ROOT, jobs), run(main_tree(), jobs), run(ROOT, forced); out = []; off = 0
    for row, n, o, f in zip(R, new, old, F):
        x = row[2][0]
        out.append(f"{x['age']} {x['employment_income']}: main UC {o[UC][0]:.0f} T {o[T][0]:.0f} now UC {n[UC][0]:.0f} T {n[T][0]:.0f} claim {f[UC][0] + f[C][0]:.0f} NI {n['p:ni_class_1_employee'][0]:.0f}")
    text = " | ".join(out)
    raise AssertionError("\n" + "\n".join("%%%" + text[i:i + 380] for i in range(0, len(text), 380)))
