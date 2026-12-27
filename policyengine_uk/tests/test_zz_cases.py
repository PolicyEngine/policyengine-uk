import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from zz_homes_lib import ROOT, main_tree, run

HH = ["household_net_income", "universal_credit", "tax_free_childcare", "warm_home_discount", "cost_of_living_means_tested_payment", "scottish_child_payment"]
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
            if any(a) or any(b): lines.append(f"{k[:10]} {','.join('%.2f'%x for x in a)} -> {','.join('%.2f'%x for x in b)}")
    text = " | ".join(lines)
    chunks = [text[i:i+380] for i in range(0, len(text), 380)]
    raise AssertionError("\n" + "\n".join(chunks))


def test_whd():
    text = []
    names = ["household_net_income", "hbai_household_net_income", "universal_credit", "tax_free_childcare", "warm_home_discount"]
    for y in (2019, 2022, 2026):
        homes = []
        for region in ("LONDON", "WALES"):
            for cat in ("MIDDLE", "HIGHER"):
                for age in (6, 13):
                    for pay in range(40000, 72000, 150):
                        homes.append(dict(families=[lone(pay, age, 10000, dla_sc_category=cat)(y)], inputs=dict(region=region)))
        job = dict(year=y, homes=homes, household=names, benunit=BU)
        claim = dict(job, homes=[dict(h, families=[dict(h["families"][0], inputs={BU[0]: False})]) for h in homes])
        (new, F), (old,) = run(ROOT, [job, claim]), run(main_tree(), [job])
        lead = [2000 - a for a in F["universal_credit"]]
        lost = [i for i in range(len(homes)) if new["warm_home_discount"][i] < old["warm_home_discount"][i] - .01]
        lower = [k for k in names[:2] for i in range(len(homes)) if new[k][i] < old[k][i] - .02]
        kept = sum(1 <= lead[i] <= 200 and new["universal_credit"][i] > 0 for i in range(len(homes)))
        took = [i for i in range(len(homes)) if 1 <= lead[i] <= 200 and new["tax_free_childcare"][i] > 0]
        text.append(f"{y}: {len(homes)} homes, top-up ahead by 1 to 200 in {sum(1 <= x <= 200 for x in lead)}: claim kept {kept}, top-up {len(took)}; lose the discount {len(lost)}, least lead among them {min([lead[i] for i in lost] or [0]):.2f}, least rise in hbai {min([new[names[1]][i] - old[names[1]][i] for i in lost] or [0]):.2f}; LOWER THAN MAIN {len(lower)}")
    raise AssertionError("\n%%%WHD " + "\n%%%".join(text))
