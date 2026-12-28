"""Made-up homes and a sum by hand for each claim, from the Acts and schemes."""
import json, random, sys

E = {2022: ([224, 389, 484], [4.20, 8.55, 10.70, 12.85]), 2025: ([266, 463, 577], [5.00, 10.20, 12.80, 15.35]), 2026: ([279, 485, 605], [5.20, 10.60, 13.30, 15.95])}
SC = {2022: ([228, 396, 490], [4.45, 8.80, 11.15, 13.30]), 2025: ([273, 474, 586], [5.35, 10.55, 13.40, 15.95]), 2026: ([286, 497, 614], [5.55, 10.95, 13.90, 16.55])}
WA = {2022: ([224, 389, 484], [5.30, 10.60, 13.35, 15.95]), 2025: ([266, 463, 577], [6.25, 12.45, 15.65, 18.70]), 2026: ([279, 485, 605], [6.70, 13.35, 16.80, 20.05])}
KI = ([279, 485, 605], [5.64, 11.50, 14.43, 17.31])
NE = {2025: ([183, 316, 394], [7.26, 14.41, 18.15, 21.78]), 2026: ([183, 316, 394], [7.54, 14.96, 18.84, 22.61])}
# year, council, country, working-age scale, share of the bill, pensioner scale
SPECS = [(2026, "MERTON", "ENGLAND", E[2026], 1, E[2026]), (2026, "OXFORD", "ENGLAND", E[2026], 1, E[2026]),
         (2026, "KINGSTON_UPON_THAMES", "ENGLAND", KI, 1, E[2026]), (2026, "NEWHAM", "ENGLAND", NE[2026], 0.7, E[2026]),
         (2025, "NEWHAM", "ENGLAND", NE[2025], 0.8, E[2025]), (2026, "WESTMINSTER", "ENGLAND", E[2026], 1, E[2026])]
SPECS += [(y, "CITY_OF_EDINBURGH", "SCOTLAND", SC[y], 1, SC[y]) for y in SC] + [(y, "CARDIFF", "WALES", WA[y], 1, WA[y]) for y in WA]
SPECS += [(y, "LEEDS", "ENGLAND", None, 1, E[y]) for y in E] + [(2026, "BELFAST", "NORTHERN_IRELAND", None, 0, None)]
# Scales read from the model: a check on who counts only.
SPECS += [(2017, "LEEDS", "ENGLAND", None, 1, "E"), (2019, "CARDIFF", "WALES", "W", 1, "W"), (2021, "CITY_OF_EDINBURGH", "SCOTLAND", "S", 1, "S"),
          (2030, "MERTON", "ENGLAND", "M", 1, "E"), (2028, "CARDIFF", "WALES", "W", 1, "W")]
ALL, HEAD, OTHER = "EVERY_JOINT_OCCUPIER", "HOUSEHOLD_HEAD_FAMILY", "OTHER_JOINT_OCCUPIERS"
CLASSES = ["FREEHOLDER", "NON_INFERIOR_LEASEHOLDER", "STATUTORY_SECURE_OR_INTRODUCTORY_TENANT", "CONTRACTUAL_LICENSEE"]


def draw(rng, n, spec):
    year, council, country, working, rate, pension = spec
    how = rng.choice(["flag", "rent"] + ["interest"] * 2 * (country == "ENGLAND"))
    limits = next((x[0] for x in (working, pension) if isinstance(x, tuple)), E[2026][0])
    def pay():
        t = rng.choice(limits)
        return rng.choice([0, 0, t - 0.01, t, t, t + 0.01, rng.randint(60, 950)])
    top = rng.choice(CLASSES)
    fams, rows = [], []
    hosts = rng.choice([1, 2, 2, 2, 2, 3])
    minor = how == "rent" and hosts > 1 and rng.random() < 0.15
    for f in range(hosts):
        young = minor and f == hosts - 1
        student = hosts > 1 and not minor and working is not None and rng.random() < 0.25
        old = not student and not young and ((working is None and country == "ENGLAND") or (pension is not None and rng.random() < 0.2))
        couple = not young and rng.random() < 0.45
        fams.append(dict(kind="occupier", old=old, couple=couple, claims=rng.random() > 0.1, blind=rng.random() < 0.07, lives=ALL, rent=how == "rent" or rng.random() < 0.25))
        spouse = couple and how != "rent" and not student and rng.random() < 0.5
        for j in range(1 + couple):
            rows.append(dict(f=f, role="adult", occupier=not (spouse and j), age=17 if young else (71 if old else 41) + j, spouse=spouse and j == 1,
                             student=student and (j == 0 or rng.random() < 0.5), pay=0, hours=0))
        if not young and rng.random() < 0.35:
            w = pay(); rows.append(dict(f=f, role="grown", age=rng.choice([20, 23]), pay=w, hours=35 if w else 0))
        if not young and rng.random() < 0.3:
            for _ in range(rng.choice([1, 1, 2])):
                w = rng.choice([0, 0, pay()]); rows.append(dict(f=f, role="leaver", age=rng.choice([18, 18, 17]), pay=w, hours=20 if w else 0, training=rng.random() < 0.4))
        if hosts > 1 and rng.random() < 0.25:
            fams[f]["lives"] = OTHER if f else HEAD
    for g in range(rng.choice([0, 1, 1, 1, 2])):
        f = len(fams); kind = rng.choice(["single", "single", "couple", "lodger", "boarder", "relative"])
        fams.append(dict(kind=kind, old=False, couple=kind == "couple", claims=True, blind=False, rent=False, lives=rng.choice([ALL, ALL, HEAD, OTHER])))
        for j in range(1 + (kind == "couple")):
            w = pay(); rows.append(dict(f=f, role="guest", age=rng.choice([18, 30]) if kind != "couple" else 30 + j, pay=w, hours=rng.choice([35, 16, 15.9]) if w else 0, student=rng.random() < 0.06, disregard=rng.random() < 0.06))
        if kind == "single" and rng.random() < 0.2:
            rows.append(dict(f=f, role="leaver", age=18, pay=0, hours=0, training=rng.random() < 0.5))
            rows[-2]["age"] = 45
    return dict(n=n, spec=spec, how=how, top=top, fams=fams, rows=rows, bill=rng.choice([0, 300, 900, 1800, 2345.67, 3600]))


def entries(h):
    n, people, units = h["n"], {}, {}
    for f, fam in enumerate(h["fams"]):
        units[f"u{n}_{f}"] = dict(members=[], is_married=fam["couple"], would_claim_uc=False, would_claim_pc=False, would_claim_child_benefit=False, would_claim_council_tax_reduction=fam["claims"],
                                  non_dependant_normally_resides_with=fam["lives"], liable_for_share_of_household_rent=bool(fam["rent"] and f and fam["kind"] == "occupier"))
    for i, r in enumerate(h["rows"]):
        kind = h["fams"][r["f"]]["kind"]
        p = dict(age=r["age"], is_household_head=i == 0, is_claimant_or_partner=r["role"] in ("adult", "guest"), employment_income=round(r["pay"] * 52, 2), weekly_hours=r["hours"], in_HE=bool(r.get("student")),
                 current_education="TERTIARY" if r.get("student") else "NOT_IN_EDUCATION", is_before_child_benefit_terminal_date=r["role"] == "leaver", is_in_approved_training=bool(r.get("training")),
                 is_blind=h["fams"][r["f"]]["blind"] and r["role"] == "adult", has_other_council_tax_discount_disregard=bool(r.get("disregard")), pays_rent_to_householder=False)
        if r["role"] == "guest" and kind in ("lodger", "relative", "boarder"):
            p.update(pays_rent_to_householder=True, householder_rent_agreement_type="COMMERCIAL", householder_relationship="CLOSE_RELATIVE" if kind == "relative" else "NOT_CLOSE_RELATIVE")
            if kind == "boarder": p["rent_paid_as_boarder"] = 3000
        if h["how"] != "interest":
            p["council_tax_liable_only_as_spouse"] = bool(r.get("spouse"))
        if h["how"] == "flag":
            p["council_tax_reduction_liable_person"] = r["role"] == "adult"
        if h["how"] == "interest":
            p["council_tax_resident_interest"] = h["top"] if r.get("occupier") else "RESIDENT_ONLY"
            p["council_tax_liability_disregard_category"] = "STUDENTS_ETC" if r.get("student") else "NOT_DISREGARDED"
        people[f"p{n}_{i}"] = p; units[f"u{n}_{r['f']}"]["members"].append(f"p{n}_{i}")
    return people, units


def by_hand(h, scales):
    year, council, country, working, rate, pension = h["spec"]
    working, pension = [scales.get(f"{year}{x}") if isinstance(x, str) else x for x in (working, pension)]
    fams, rows, tags = h["fams"], h["rows"], set()
    adult = lambda r: r["age"] >= 18
    # LGFA 1992 ss 6 and 9.
    first = [r for r in rows if r.get("occupier") and adult(r)]
    if h["how"] == "interest" and any(r["student"] for r in first) and not all(r["student"] for r in first):
        first = [r for r in first if not r["student"]]
    liable = list(first)
    for r in rows:
        if r["role"] == "adult" and adult(r) and r not in liable and any(x["f"] == r["f"] for x in first) and not (h["how"] == "interest" and r["student"]):
            if r.get("spouse") or h["how"] != "interest": liable.append(r)
    home = {r["f"] for r in rows if r["role"] == "adult"}  # the families at home here
    lives = lambda f, w: home if w == ALL or len(home) == 1 else home & {0} if w == HEAD else home - {0}
    newham = lambda f: council == "NEWHAM" and not fams[f]["old"]
    oxford = lambda f: council == "OXFORD" and not fams[f]["old"]
    shut = lambda r, f: r.get("student") and not newham(f)
    claimants = {r["f"] for r in liable if not shut(r, r["f"])}
    if len(home) == 1: claimants = {r["f"] for r in liable}
    awards, cuts = [], []
    for f, fam in enumerate(fams):
        scale = pension if fam["old"] else working
        if f not in claimants or scale is None:
            awards.append(0.0); cuts.append(0.0); continue
        def split(people, tax=False):
            people = [r for r in people if len(home) == 1 or not shut(r, f)]
            own = [r for r in people if r["f"] == f]
            if tax and len(own) == len(people): return 1
            if oxford(f): return max(1, len(people) - max(0, len(own) - 1))
            if not tax:
                people = [r for r in people if not r.get("spouse")]
                if len(own) > 1 and {r["f"] for r in people} == {f} and len(people) > 1:
                    if h["how"] != "interest": tags.add("couple are the only hosts, interests not entered"); return 1
                    if len({r["f"] for r in liable}) == 1: tags.add("couple of owners alone")
            return max(1, len(people))
        total = 0.0
        groups = {}
        for i, r in enumerate(rows):
            if r in liable or not adult(r): continue
            groups.setdefault((r["f"], "pair" if r["role"] in ("adult", "guest") else i), []).append(r)
        for (g, _), who in groups.items():
            role, unit = who[0]["role"], fams[g]
            where = home if role == "adult" else set(lives(g, unit["lives"]))
            if role == "guest" and unit["kind"] in ("lodger", "boarder"): where = where - {0}
            if role in ("adult", "leaver"): where = where - {g}
            if f not in where: continue
            if role == "leaver" and who[0].get("training") and country == "SCOTLAND" and year >= 2022 and not fam["old"]: continue
            pay, best = sum(r["pay"] for r in who), 0.0
            for r in who:
                if r.get("student") or r.get("disregard") and (council != "WESTMINSTER" or fam["old"]): continue
                best = max(best, scale[1][sum(pay >= t - 1e-9 for t in scale[0]) if r["hours"] >= 16 else 0])
            if council == "OXFORD" and not fam["old"] and any(r["hours"] >= 16 for r in who) and any(not (r.get("student") or r.get("disregard")) for r in who):
                best = scale[1][sum(pay >= t - 1e-9 for t in scale[0])]
            total += 52 * best / split([r for r in liable if r["f"] in where])
            if role == "leaver" and g in claimants: tags.add("claiming family's leaver")
            if role != "adult" and unit["lives"] == OTHER and not {r["f"] for r in liable} - {0}: tags.add("lives with somebody not liable")
        if fam["blind"]: total = 0.0
        cuts.append(total)
        awards.append(max(0.0, h["bill"] / split(liable, tax=True) * (1 if fam["old"] else rate) - total) * fam["claims"])
    if country == "ENGLAND" and sum(awards) > h["bill"]:  # no more than the bill in all
        old = sum(a for a, x in zip(awards, fams) if x["old"]); rest = sum(awards) - old
        if rest: awards = [a if x["old"] else a * max(0, h["bill"] - old) / rest for a, x in zip(awards, fams)]
    return awards, cuts, sorted(tags)


def homes(count):
    rng = random.Random(31231228)
    return [draw(rng, n, SPECS[n % len(SPECS)]) for n in range(count)]


def main():
    import numpy as np
    from policyengine_uk import Simulation
    from policyengine_uk.system import system
    every = homes(int(sys.argv[2])); out = dict(homes=[None] * len(every), scales={}, stops=[])
    for spec in SPECS:
        for key in (spec[3], spec[5]):
            if isinstance(key, str):
                la = system.parameters(str(spec[0])).gov.local_authorities
                p = {"S": lambda: la.scotland, "W": lambda: la.wales, "E": lambda: la.england, "M": lambda: la.merton}[key]().council_tax_reduction
                p = (p.pensioners if key == "E" else p).non_dep_deduction.amount
                out["scales"][f"{spec[0]}{key}"] = [[float(x) for x in p.thresholds[1:]], [float(x) for x in p.amounts]]
    for year, how in sorted({(h["spec"][0], h["how"]) for h in every}):
        chosen = [h for h in every if (h["spec"][0], h["how"]) == (year, how)]
        d = lambda facts: {k: v if k == "members" else {year: v} for k, v in facts.items() if k == "members" or k in system.variables}
        people, units, houses = {}, {}, {}
        for h in chosen:
            p, u = entries(h)
            people.update({k: d(v) for k, v in p.items()}); units.update({k: d(v) for k, v in u.items()})
            houses[f"h{h['n']}"] = d(dict(members=list(p), country=h["spec"][2], local_authority=h["spec"][1], council_tax=h["bill"], savings=0))
        try:
            sim = Simulation(situation=dict(people=people, benunits=units, households=houses))
            award, hb = [np.asarray(sim.calculate(v, year)) for v in ("simulated_council_tax_reduction_benunit", "housing_benefit")]
        except Exception as e:
            out["stops"].append([year, how, repr(e)[:300]]); continue
        place = {u: i for i, u in enumerate(units)}
        for h in chosen:
            ids = [place[f"u{h['n']}_{f}"] for f in range(len(h["fams"]))]
            out["homes"][h["n"]] = [[float(award[i]) for i in ids], [float(hb[i]) for i in ids]]
    json.dump(out, open(sys.argv[1], "w"))


if __name__ == "__main__":
    main()
