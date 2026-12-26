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
 (2026, "LONDON", [par(35000), kid(13, 20130505, 6000, **M)], NO, {T: 0}, {T: 1200}),
 (2026, "LONDON", [par(35000), kid(11, 20150505, 3650, **M)], NO, {T: 306}, {T: 730}),
 (2026, "LONDON", [par(35000), kid(17, 20091005, 3650, **P)], NO, {T: 0}, {T: 306}),
 (2026, "LONDON", [par(35000), kid(5, 20210505, 15000, **M)], NO, {T: 2000}, {T: 3000}),
 (2026, "LONDON", [par(35000), kid(10, 20160505, 20000, **M)], NO, {T: 2000}, {T: 4000}),
 (2017, "LONDON", [par(35000), kid(8, 20090505, 6000, **M), kid(10, 20070505, 6000)], NO, {T: 532.60}, {T: 2301.37}),
 (2026, "LONDON", [par(0), kid(8, 20180505, 0, **M)], {}, {UC: 8746.08}, {UC: 10723.56}),
 (2026, "LONDON", [par(48000), kid(13, 20130505, 10000, **M)], {}, {UC: 1563.58, T: 0}, {UC: 3541.06, T: 0}),
 (2026, "LONDON", [par(54000), kid(13, 20130505, 10000, **M)], {}, {UC: 0, T: 0}, {UC: 0, T: 2000}),
 (2023, "SCOTLAND", [par(48000), kid(3, 20200505, 10000)], {}, {T: 2000}, {UC: 648, S: 1300, C: 900}),
 (2022, "LONDON", [par(41000), kid(6, 20160505, 10000)], {}, {T: 2000}, {UC: 1882.09, C: 650}),
 (2022, "LONDON", [par(42000), kid(6, 20160505, 10000)], {}, {T: 2000}, {T: 2000}),
 (2026, "SCOTLAND", [par(63000), kid(2, 20240505, 14000)], {}, {T: 2000}, {UC: 424.04, S: 1466.40}),
 (2026, "LONDON", [par(14000, **ST), kid(11, 20150505, 5200)], STI, {G: 0, T: 435.95}, {G: 1093.90, T: 435.95}),
 (2026, "LONDON", [par(14000, **ST), kid(13, 20130505, 5200, **M)], STI, {G: 4420, T: 0}, {G: 0, T: 1040}),
 (2015, "SCOTLAND", [par(32527), kid(6, 20090505, 17000, **M)], dict(would_claim_uc_childcare=False), {}, {}),
 (2023, "LONDON", [par(45450), kid(13, 20100505, 7000, **M)], {}, {UC: 0, T: 0}, {T: 1400}),
 (2023, "LONDON", [par(33060), par(22040), kid(13, 20100505, 16000, **M)], {}, {UC: 660}, {UC: 2416}),
 (2022, "SCOTLAND", [par(42725), kid(13, 20090505, 2250, **M), kid(3, 20190505, 1125)], {}, {T: 150}, {T: 450}),
 (2017, "LONDON", [par(14000, **ST), kid(9, 20080105, 5200)], STI, {G: 0}, {G: 2329.08}),
 # over State Pension age and at work: no National Insurance, so nothing was cut
 *[(2022, "LONDON", [par(p, age=68), dict(par(9000), age=40), kid(13, 20090505, 16000, **M)], {}, {}, {}) for p in (44000, 45000, 46000, 47000, 48000, 49000)],
 *[(2021, "LONDON", [par(p), kid(13, 20080505, 10000, **M)], {}, {}, {}) for p in (39000, 39500, 40000)],
 *[(2021, "WALES", [par(p), kid(6, 20150505, 10000, dla_sc_category="HIGHER"), kid(10, 20110505, 0)], {}, {}, {}) for p in (54000, 56000)],
 *[(2021, "LONDON", [par(p), kid(13, 20080505, 10000, dla_sc_category="HIGHER")], {}, {}, {}) for p in (48000, 49000, 50000)],
 # does not take Tax-Free Childcare
 (2026, "LONDON", [par(54000), kid(13, 20130505, 10000, **M)], dict(would_claim_tfc=False), {}, {}),
]
def test_body():
    homes = [(y, dict(families=[dict(people=p, inputs=i)], inputs=dict(region=r))) for y, r, p, i, _, _ in R]
    homes[15][1]["inputs"]["council_tax"] = 974 
    jobs = [dict(year=y, homes=[h], household=HH, benunit=["forgoes_universal_credit_for_tax_free_childcare"], person=["ni_class_1_employee"]) for y, h in homes]
    new, old = run(ROOT, jobs), run(main_tree(), jobs); out = []; off = 0
    for i, (row, n, o) in enumerate(zip(R, new, old)):
        wrong = [f"{w} {k[:9]} {x[k][0]:.2f} not {v}" for w, x, e in (("main", o, row[4]), ("now", n, row[5])) for k, v in e.items() if abs(x[k][0] - v) > (.6 if v == int(v) else .01)]
        off += len(wrong)
        out.append(f"#{i} {row[0]} {row[1][:3]} {'OK' if not wrong else 'WRONG ' + str(wrong)}" + ("" if not wrong and i < 15 else " " + "; ".join(f"{k[:9]} {o[k][0]:.2f}->{n[k][0]:.2f}" for k in HH if abs(o[k][0]) + abs(n[k][0]) > 0) + f" NI {n['p:ni_class_1_employee'][0]:.0f}"))
    text = f"{off} off | " + " | ".join(out)
    raise AssertionError("\n" + "\n".join("%%%" + text[i:i + 380] for i in range(0, len(text), 380)))
