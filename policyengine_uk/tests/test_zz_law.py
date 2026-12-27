import sys, itertools
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import zz_homes_lib as lib

P = {2022: dict(sa=334.91, sac=525.72, c1=290.00, c2=244.58, wa=573, dis=132.89, sev=414.88),
     2023: dict(sa=368.74, sac=578.82, c1=315.00, c2=269.58, wa=631, dis=146.31, sev=456.89)}
def cap(y, k, n):
    old = 646.35 if n == 1 else 1108.04
    return old if y == 2022 or k < 2 else (950.92 if n == 1 else 1630.15)
def ni(y, k, m, law):
    if y == 2022: pt, r, u = (823, .1325, .0325) if (k < 3 or not law) else (1048, .1325, .0325) if k < 7 else (1048, .12, .02)
    else: pt, r, u = (1048, .12, .02) if (k < 9 or not law) else (1048, .10, .02)
    if not law and y == 2022: pt, u = 9880 / 12, .0273
    if not law and y == 2023: pt = 241.73 * 52 / 12
    return r * max(min(m, 50270 / 12) - pt, 0) + u * max(m - 50270 / 12, 0)
def months(y, pays, taxes, kids, law):
    p = P[y]; out = []
    kids = sorted(kids, key=lambda c: c[0])
    base = p["sac" if len(pays) == 2 else "sa"]
    for i, (born, care, cat) in enumerate(kids):
        base += p["c1"] if i == 0 and born < 20170406 else p["c2"]
        base += {"MIDDLE": p["dis"], "HIGHER": p["sev"]}.get(cat, 0)
    n = sum(c[1] > 0 for c in kids); care = sum(c[1] for c in kids) / 12
    for k in range(12):
        net = sum(x / 12 - t / 12 - ni(y, k, x / 12, law) for x, t in zip(pays, taxes))
        out.append(base + (min(.85 * care, cap(y, k, n)) if n else 0) - .55 * max(net - p["wa"], 0))
    return out

HH = ["household_net_income",  "universal_credit", "tax_free_childcare", "cost_of_living_means_tested_payment", "scottish_child_payment", "winter_heating_payment", "hbai_household_net_income", "warm_home_discount"]
CH = "forgoes_universal_credit_for_tax_free_childcare"

def test_law():
    text = []
    for y in (2022, 2023):
        meta, homes = [], []
        kinds = [(None, 6), ("MIDDLE", 6), ("MIDDLE", 13), ("HIGHER", 6), ("HIGHER", 13)]
        for region, couple, care, (cat, age), two in itertools.product(("LONDON", "SCOTLAND"), (0, 1), (0, 1500, 2500, 4000, 7000, 10000, 16000), kinds, (0, 1)):
            for step in range(20):
                pay = 21000 + step * 1700 + care * (0.35 if care < 10000 else 1.0) + (8000 if couple else 0) + (6000 if two else 0) + (5000 if cat else 0) + (4000 if cat == "HIGHER" else 0)
                pays = [round(pay * .6), round(pay * .4)] if couple else [round(pay)]
                kids = [((y - age) * 10000 + 505, care, cat)] + ([((y - 3) * 10000 + 505, care * .5, None)] if two else [])
                people = [dict(age=39 - i, employment_income=x, hours_worked=1900, is_parent=True, is_claimant_or_partner=True) for i, x in enumerate(pays)]
                people += [dict(age=y - b // 10000, date_of_birth=b, childcare_expenses=c, is_parent=False, is_claimant_or_partner=False, **({"dla_sc_category": k} if k else {})) for b, c, k in kids]
                homes.append((people, region)); meta.append((region, pays, kids, cat))
        def job(choice): return dict(year=y, homes=[dict(families=[dict(people=p, inputs={} if choice is None else {CH: choice})], inputs=dict(region=r)) for p, r in homes], household=HH, benunit=[CH], person=["uc_income_tax_on_earnings"])
        new, F, T = lib.run(lib.ROOT, [job(None), job(False), job(True)]); old, = lib.run(lib.main_tree(), [job(None)])
        C = {}; bad = {}; i = 0; off = 0
        def cnt(k, why=None):
            C[k] = C.get(k, 0) + 1
            if why: bad.setdefault(k, []).append(why)
        for h, (region, pays, kids, cat) in enumerate(meta):
            t = new["p:uc_income_tax_on_earnings"][i:i + len(pays)]; i += len(homes[h][0])
            uc = F["universal_credit"][h]; off = max(off, abs(max(sum(months(y, pays, t, kids, False)), 0) - uc))
            law = [max(x, 0) for x in months(y, pays, t, kids, True)]; on = [x > .005 for x in law]
            fv = {k: F[k][h] for k in HH}; top = T[HH[0]][h]; tfc = T["tax_free_childcare"][h]
            N = {k: new[k][h] for k in HH}; O = {k: old[k][h] for k in HH}
            cnt("homes"); had = "topup" if O["tax_free_childcare"] > 0 else "award" if O["universal_credit"] > 0 else "neither"
            c0, c1 = O["tax_free_childcare"] > 0, N["universal_credit"] <= 0
            if abs(N[HH[0]] - O[HH[0]]) > .02: cnt(f"moves {cat} {had} -> {'topup' if N['tax_free_childcare'] > 0 else 'award' if N['universal_credit'] > 0 else 'neither'}")
            for first in ((True, False) if y == 2023 else (True,)):
                col = (326 * on[1] + 324 * on[5]) if y == 2022 else (301 * first * any(on) + 300 * on[5] + 299 * on[8])
                claim = fv[HH[0]] - sum(fv[k] for k in ("universal_credit", "cost_of_living_means_tested_payment", "scottish_child_payment", "winter_heating_payment")) + sum(law) + col + fv["scottish_child_payment"] * sum(on) / 12 + fv["winter_heating_payment"] * on[7]
                if uc <= 0: claim = fv[HH[0]]
                best = max(claim, top); takes = top > claim + .02 or (uc <= 0 and tfc > 0)
                tag = f"{region[:3]} {pays} {kids[0][0]//10000} care {kids[0][1]} n{len(kids)} {cat} had {had} law claim {claim - top:+.0f} T {tfc:.0f} A {uc:.0f}/{sum(law):.0f} mths {sum(on)} first {int(first)}"
                d1, d0 = abs(N[HH[0]] - best), abs(O[HH[0]] - best)
                PAY = ("universal_credit", "tax_free_childcare", "cost_of_living_means_tested_payment", "scottish_child_payment", "winter_heating_payment")
                lawsum = tfc if takes else (0 if uc <= 0 else sum(law) + col + fv["scottish_child_payment"] * sum(on) / 12 + fv["winter_heating_payment"] * on[7])
                s1, s0 = abs(sum(N[k] for k in PAY) - lawsum), abs(sum(O[k] for k in PAY) - lawsum)
                cnt("compared")
                if s1 > s0 + .02: cnt("SUM FURTHER", f"{s0:.0f}->{s1:.0f} " + tag)
                if s1 < s0 - .02: cnt("sum nearer")
                if abs(claim - top) > .02 and c1 != takes and had != "neither" and c0 == takes: cnt("choice wrong now")
                if d1 > d0 + .02: cnt("NET FURTHER", f"{d0:.0f}->{d1:.0f} " + tag)
                for k, lawv in (("universal_credit", 0 if takes else sum(law)), ("tax_free_childcare", tfc if takes else 0)):
                    a, b = abs(N[k] - lawv), abs(O[k] - lawv)
                    if a > b + .02: C["largest " + k[:9]] = max(C.get("largest " + k[:9], 0), round(a - b, 2))
                    if a > b + .02: cnt("FURTHER " + k[:9], f"{b:.0f}->{a:.0f} " + tag)
                if abs(claim - top) > .02:
                    if (c1 != takes) and had != "neither" and (c0 == takes): cnt("CHOICE FURTHER", tag)
                    if c1 == takes: cnt("choice right")
            if N["hbai_household_net_income"] < O["hbai_household_net_income"] - .02 or N[HH[0]] < O[HH[0]] - .02: cnt("LOWER THAN MAIN", tag)
        text.append(f"{y} {C} largest award gap {off:.2f} BAD " + " ## ".join(k + ": " + " ; ".join(v[:9]) for k, v in bad.items()))
    text = " || ".join(text)
    raise AssertionError("\n" + "\n".join("%%%" + text[i:i + 380] for i in range(0, len(text), 380)))
