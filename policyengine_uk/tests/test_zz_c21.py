"""Throwaway check: 2021-22 by assessment period, beside main."""
import itertools, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import zz_homes_lib as lib

HH = ["household_net_income", "universal_credit", "tax_free_childcare", "council_tax_reduction", "northern_ireland_energy_payment", "scottish_child_payment", "warm_home_discount"]
CH = "forgoes_universal_credit_for_tax_free_childcare"
BU = [CH, "uc_maximum_amount", "uc_earned_income", "uc_work_allowance", "uc_unearned_income"]

def months(top, taxed_base, wa, other, year):
    """The law's twelve periods, ending 5 May to 5 April."""
    out = []
    for k in range(12):
        if year == 2021:
            m = (top - 6 * 86.67) / 12 + (86.67 if k < 6 else 0)
            rate, allow = (.63, wa) if k < 7 else (.55, wa + 42)
        else:
            m, rate, allow = top / 12, .55 if year > 2021 else .63, wa
        out.append(max(0, m - rate * max(0, taxed_base / 12 - allow) - other / 12))
    return out

def test_2021():
    text = []
    for y in (2021,):
        homes, tags = [], []
        for region, couple, cat, age, care, rent, two in itertools.product(("LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND"), (0, 1), ("MIDDLE", "HIGHER"), (6, 13), (4000, 10000, 16000), (0, 1), (0, 1)):
            if y != 2021 and (two or rent): continue
            for step in range(9 if y == 2021 else 7):
                start = 27000 + (13000 if care >= 10000 else care * 1.2) + (6000 if couple else 0) + (6000 if cat == "HIGHER" else 0) + (9000 if two else 0) + (5000 if rent else 0)
                pay = start + step * 1300 - 2000
                pays = [round(pay * .6), round(pay * .4)] if couple else [round(pay)]
                people = [dict(age=39, employment_income=p, hours_worked=1900, is_parent=True, is_claimant_or_partner=True) for p in pays]
                people.append(dict(age=age, date_of_birth=(y - age) * 10000 + 505, childcare_expenses=care, is_parent=False, is_claimant_or_partner=False, dla_sc_category=cat))
                if two: people.append(dict(age=8, date_of_birth=(y - 8) * 10000 + 505, childcare_expenses=3000, is_parent=False, is_claimant_or_partner=False))
                inp = dict(region=region)
                if rent: inp.update(rent=9000, tenure_type="RENT_PRIVATELY")
                homes.append((people, inp)); tags.append(f"{region[:3]} {'+'.join(map(str,pays))} {cat[:3]} {age} care {care} rent {rent} n{1+two}")
        def job(c): return dict(year=y, homes=[dict(families=[dict(people=p, inputs={} if c is None else {CH: c})], inputs=i) for p, i in homes], household=HH, benunit=BU)
        new, F, T = lib.run(lib.ROOT, [job(None), job(False), job(True)]); old, = lib.run(lib.main_tree(), [job(None)])
        C, bad, off = {}, {}, 0
        def cnt(k, why=None, size=0):
            C[k] = C.get(k, 0) + 1
            if why: bad.setdefault(k, []).append((size, why))
        for h, tag in enumerate(tags):
            top, e, wa, un = [F["bu:" + v][h] for v in BU[1:]]
            base = e + wa if e > 0 else 0
            model = max(0, top - (.55 if y > 2021 else .63) * e - un)
            off = max(off, abs(model - F["universal_credit"][h]))
            law = months(top, base, wa / 12, un, y); A = sum(law); share = sum(x > 0 for x in law) / 12
            claimnie = 200 * (tag[:3] == "NOR") if y == 2021 and F["northern_ireland_energy_payment"][h] == 0 and A > .02 else 0
            scp = F["scottish_child_payment"][h] if F["universal_credit"][h] > 0 else 0
            claim = F[HH[0]][h] - F["universal_credit"][h] - F["tax_free_childcare"][h] * (A > .02) - scp + A + scp * share + claimnie
            top_net, tfc = T[HH[0]][h], T["tax_free_childcare"][h]
            takes = top_net > claim + .02 or A <= .02; best = max(claim, top_net)
            cnt("homes")
            N = [new[k][h] for k in HH[:3]]; O = [old[k][h] for k in HH[:3]]
            if abs(N[0] - O[0]) > .02 or abs(N[1] - O[1]) > .02: cnt("moved")
            lawsum = tfc if takes else A + scp * share
            sums = [sum(z[k][h] for k in ("universal_credit", "tax_free_childcare", "scottish_child_payment")) for z in (new, old)]
            nie = [z["northern_ireland_energy_payment"][h] for z in (new, old, F)]; sums = [a + b for a, b in zip(sums, nie)]; lawsum += 0 if takes else (nie[2] or 200 * (tag[:3] == "NOR"))
            s1, s0 = abs(sums[0] - lawsum), abs(sums[1] - lawsum)
            if s1 < s0 - .02: cnt("sum nearer")
            if s1 > s0 + .02:
                cnt("SUM FURTHER " + tag[:3], f"{tag} main {sums[1]:.0f} now {sums[0]:.0f} law {lawsum:.0f} net {old[HH[0]][h]:.0f}>{new[HH[0]][h]:.0f} law {best:.0f} " + " ".join(f"{k} {old[k][h]:.0f}>{new[k][h]:.0f}" for k in HH if abs(old[k][h] - new[k][h]) > .02), s1 - s0)
                if s1 - (new["domestic_rate_rebate"][h] - old["domestic_rate_rebate"][h] if "domestic_rate_rebate" in new else 0) > s0 + .02: cnt("still further with rebate")
            line = f"{tag}: main net {O[0]:.0f} UC {O[1]:.0f} TFC {O[2]:.0f}; now {N[0]:.0f} {N[1]:.0f} {N[2]:.0f}; law {best:.0f} {0 if takes else A:.0f} {tfc if takes else 0:.0f} (model award {F['universal_credit'][h]:.0f}, by month {A:.0f})"
            if N[0] < O[0] - .02: cnt("LOWER THAN MAIN", line, O[0] - N[0])
            kind = "award" if O[1] > 0 else "topup" if O[2] > 0 else "neither"
            for k, l, n, o in zip(("NET", "UC", "TFC"), (best, 0 if takes else A, tfc if takes else 0), N, O):
                if abs(n - l) > abs(o - l) + .02: C["largest " + k] = max(C.get("largest " + k, 0), round(abs(n - l) - abs(o - l), 2))
                if abs(n - l) > abs(o - l) + .02: cnt("FURTHER " + k + " had " + kind + (" model award 0" if F["universal_credit"][h] <= 0 else ""), line, abs(n - l) - abs(o - l))
            cn, co = new["bu:" + CH][h] > 0, old["bu:" + CH][h] > 0
            if cn != takes and co == takes: cnt("CHOICE TURNS WRONG", line, claim - top_net)
        text.append(f"{y} {C} model check {off:.2f} BAD " + " ## ".join(k + ": " + " ; ".join(w for _, w in sorted(v, reverse=True)[:13]) for k, v in bad.items() if k.startswith("SUM")))
    text = " || ".join(text)
    raise AssertionError("\n" + "\n".join("%%%" + text[i:i + 380] for i in range(0, len(text), 380)))
