import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from zz_homes_lib import ROOT, main_tree, run

HH = ["household_net_income", "hbai_household_net_income", "universal_credit", "tax_free_childcare", "warm_home_discount",
      "cost_of_living_means_tested_payment", "scottish_child_payment", "winter_heating_payment", "council_tax_reduction",
      "best_start_foods", "best_start_grant", "income_tax", "national_insurance", "childcare_grant", "uc_maximum_amount", "uc_income_reduction",
      "uc_standard_allowance", "uc_child_element", "uc_childcare_element", "uc_disability_elements", "uc_work_allowance", "uc_earned_income"]
BU = ["forgoes_universal_credit_for_tax_free_childcare"]

def lone(pay, age, care, month=5, **kid):
    def make(year):
        return dict(people=[dict(age=39, employment_income=pay, hours_worked=1900, is_parent=True, is_claimant_or_partner=True),
            dict(age=age, date_of_birth=(year - age) * 10000 + month * 100 + 5, childcare_expenses=care, is_parent=False, is_claimant_or_partner=False, **kid)], inputs={})
    return make

M = dict(dla_sc_category="MIDDLE"); H = dict(dla_sc_category="HIGHER")
CASES = [
 (2026, "LONDON", [lone(54500, 6, 16000, **M)]), (2026, "LONDON", [lone(47000, 13, 10000, **M)]),
 (2026, "LONDON", [lone(48000, 13, 10000, **M)]), (2026, "LONDON", [lone(48000, 13, 10000, **M)] * 2),
 (2026, "LONDON", [lone(54000, 13, 10000, **M)]), (2026, "LONDON", [lone(58000, 6, 16000, **M)]),
 (2026, "LONDON", [lone(50000, 13, 10000, **M)]), (2026, "SCOTLAND", [lone(48000, 13, 10000, **M)] * 2),
 (2026, "SCOTLAND", [lone(63000, 2, 14000)]),
 (2017, "LONDON", [lone(39500, 8, 10000, **M)]),
] + [(y, "LONDON", [lone(p, a, c, **k)]) for y in (2022, 2023) for p, a, c, k in
     [(39500, 6, 10000, M), (39500, 6, 16000, M), (42500, 13, 10000, M), (58000, 6, 16000, M), (50000, 13, 10000, M), (41000, 6, 10000, {}), (42000, 6, 10000, {}), (43000, 6, 10000, {})]
] + [(y, "SCOTLAND", [lone(48000, 13, 10000, **M)] * 2) for y in (2022, 2023)] + [(y, "LONDON", [lone(48000, 13, 10000, **M)] * 2) for y in (2022, 2023)]

def test_cases():
    jobs = [dict(year=y, homes=[dict(families=[f(y) for f in fams], inputs=dict(region=r))], household=HH, benunit=BU) for y, r, fams in CASES]
    new, old = run(ROOT, jobs), run(main_tree(), jobs)
    lines = []
    for (y, r, fams), n, o in zip(CASES, new, old):
        kid = fams[0](y)["people"][1]; pay = fams[0](y)["people"][0]["employment_income"]
        lines.append(f"## {y} {r} x{len(fams)} pay {pay} age {kid['age']} care {kid['childcare_expenses']} {kid.get('dla_sc_category','-')}")
        for k in n:
            a, b = o[k], n[k]
            if any(a) or any(b): lines.append(f"{k[:26]} {','.join('%.2f'%x for x in a)} -> {','.join('%.2f'%x for x in b)}")
    text = " | ".join(lines)
    chunks = [text[i:i+380] for i in range(0, len(text), 380)]
    raise AssertionError("\n" + "\n".join(chunks))
