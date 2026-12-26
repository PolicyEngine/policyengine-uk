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
    if not law and y == 2022: pt = 9880 / 12
    if not law and y == 2023: pt = 12584 / 12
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

HH = ["household_net_income", "universal_credit", "tax_free_childcare", "cost_of_living_means_tested_payment", "scottish_child_payment", "winter_heating_payment"]
CH = "forgoes_universal_credit_for_tax_free_childcare"

def test_law():
    text = []
    for y in (2022, 2023):
        meta, homes = [], []
        for region, couple, care, cat, two in itertools.product(("LONDON", "SCOTLAND"), (0, 1), (1500, 2500, 4000, 7000, 10000, 16000), (None, "MIDDLE", "HIGHER"), (0, 1)):
            for step in range(22):
                pay = 21000 + step * 1700 + care * (0.35 if care < 10000 else 1.0) + (8000 if couple else 0) + (6000 if two else 0) + (5000 if cat else 0) + (4000 if cat == "HIGHER" else 0)
                pays = [round(pay * .6), round(pay * .4)] if couple else [round(pay)]
                kids = [((y - 6) * 10000 + 505, care, cat)] + ([((y - 3) * 10000 + 505, care * .5, None)] if two else [])
                people = [dict(age=39 - i, employment_income=x, hours_worked=1900, is_parent=True, is_claimant_or_partner=True) for i, x in enumerate(pays)]
                people += [dict(age=y - b // 10000, date_of_birth=b, childcare_expenses=c, is_parent=False, is_claimant_or_partner=False, **({"dla_sc_category": k} if k else {})) for b, c, k in kids]
                homes.append((people, region)); meta.append((region, pays, kids, cat))
        def job(choice): return dict(year=y, homes=[dict(families=[dict(people=p, inputs={} if choice is None else {CH: choice})], inputs=dict(region=r)) for p, r in homes], household=HH, benunit=[CH], person=["uc_income_tax_on_earnings"])
        new, F, T = lib.run(lib.ROOT, [job(None), job(False), job(True)]); old, = lib.run(lib.main_tree(), [job(None)])
        C = {}; bad = []; i = 0; off = 0
        def cnt(k): C[k] = C.get(k, 0) + 1
        for h, (region, pays, kids, cat) in enumerate(meta):
            t = new["p:uc_income_tax_on_earnings"][i:i + len(pays)]; i += len(homes[h][0])
            flat = sum(max(x, 0) for x in months(y, pays, t, kids, False)); uc = F["universal_credit"][h]
            ms = months(y, pays, t, kids, False)
            mod = max(sum(ms), 0); off = max(off, abs(mod - uc))
            if abs(mod - uc) > .5: cnt("model award not mine"); 
            if abs(mod - uc) > .5 and len(bad) < 3: bad.append(f"AWARD {y} {region} {pays} {kids} mine {mod:.2f} model {uc:.2f}")
            law = [max(x, 0) for x in months(y, pays, t, kids, True)]; on = [x > .005 for x in law]
            fv = {k: F[k][h] for k in HH}
            col = (326 * on[1] + 324 * on[5]) if y == 2022 else (301 * on[0] + 300 * on[5] + 299 * on[8])
            if not fv["cost_of_living_means_tested_payment"]: col = 0
            claim = fv[HH[0]] - sum(fv[k] for k in ("universal_credit",) + tuple(HH[3:])) + sum(law) + col + fv["scottish_child_payment"] * sum(on) / 12 + fv["winter_heating_payment"] * on[7]
            top = T[HH[0]][h]; c0, c1 = old["bu:" + CH][h], new["bu:" + CH][h]
            v = {0.0: claim, 1.0: top}; cnt("homes")
            can = T["tax_free_childcare"][h] > 0
            best = max(claim, top) if can and top > claim else claim
            if c0 != c1: cnt(f"choice moves {cat} {int(c0)}->{int(c1)}")
            tag = f"{y} {region[:3]} {pays} care {kids[0][1]} n{len(kids)} {cat} main {int(c0)} new {int(c1)} law claim {claim - top:+.2f} against top-up {T['tax_free_childcare'][h]:.2f} award model {uc:.2f} law {sum(law):.2f} months {sum(on)}"
            if v[c1] < v[c0] - .02: cnt("CHOICE FURTHER"); bad.append("CHOICE " + tag)
            d1, d0 = abs(new[HH[0]][h] - best), abs(old[HH[0]][h] - best)
            if d1 > d0 + .02: cnt("NET FURTHER"); bad.append(f"NET {d0:.2f}->{d1:.2f} " + tag)
            cnt("choice right new" if abs(v[c1] - best) < .02 else "choice wrong new"); cnt("choice right main" if abs(v[c0] - best) < .02 else "choice wrong main")
        text.append(f"{y} {C} largest award gap {off:.2f} BAD " + " ; ".join(bad[:30]))
    text = " || ".join(text)
    print("\n".join("%%%" + text[i:i + 380] for i in range(0, len(text), 380)))
    assert False, "prints its figures"
