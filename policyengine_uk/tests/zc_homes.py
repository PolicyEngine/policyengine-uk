"""Random made-up homes put together from parts, and a sum by hand for each claim."""

import json
import random
import sys

E26 = ([279, 485, 605], [5.20, 10.60, 13.30, 15.95])
E25 = ([266, 463, 577], [5.00, 10.20, 12.80, 15.35])
S26 = ([286, 497, 614], [5.55, 10.95, 13.90, 16.55])
S25 = ([273, 474, 586], [5.35, 10.55, 13.40, 15.95])
S22 = ([228, 396, 490], [4.45, 8.80, 11.15, 13.30])
W26 = ([279, 485, 605], [6.70, 13.35, 16.80, 20.05])
W25 = ([266, 463, 577], [6.25, 12.45, 15.65, 18.70])
N26 = ([183, 316, 394], [7.54, 14.96, 18.84, 22.61])
N25 = ([183, 316, 394], [7.26, 14.41, 18.15, 21.78])
N23 = ([183, 316, 394], [6.60, 13.10, 16.50, 19.80])
K26 = ([279, 485, 605], [5.64, 11.50, 14.43, 17.31])
SETS = [
    (2026, "MERTON", "ENGLAND", E26, 1, E26),
    (2026, "KINGSTON_UPON_THAMES", "ENGLAND", K26, 1, E26),
    (2026, "WESTMINSTER", "ENGLAND", E26, 1, E26),
    (2026, "NEWHAM", "ENGLAND", N26, 0.7, E26),
    (2025, "NEWHAM", "ENGLAND", N25, 0.8, E25),
    (2023, "NEWHAM", "ENGLAND", N23, 0.9, None),
    (2026, "OXFORD", "ENGLAND", E26, 1, E26),
    (2026, "LEEDS", "ENGLAND", None, 1, E26),
    (2025, "LEEDS", "ENGLAND", None, 1, E25),
    (2026, "GLASGOW_CITY", "SCOTLAND", S26, 1, S26),
    (2025, "GLASGOW_CITY", "SCOTLAND", S25, 1, S25),
    (2022, "GLASGOW_CITY", "SCOTLAND", S22, 1, S22),
    (2026, "SWANSEA", "WALES", W26, 1, W26),
    (2025, "SWANSEA", "WALES", W25, 1, W25),
    (2026, "BELFAST", "NORTHERN_IRELAND", None, 0, None),
    # Scale read from the model's parameters: a check on who counts only.
    (2020, "GLASGOW_CITY", "SCOTLAND", "S", 1, "S"),
    (2021, "GLASGOW_CITY", "SCOTLAND", "S", 1, "S"),
    (2019, "SWANSEA", "WALES", "W", 1, "W"),
    (2017, "LEEDS", "ENGLAND", None, 1, "E"),
    (2030, "GLASGOW_CITY", "SCOTLAND", "S", 1, "S"),
    (2030, "MERTON", "ENGLAND", "M", 1, "E"),
]
ALL, HEAD, OTHER = (
    "EVERY_JOINT_OCCUPIER",
    "HOUSEHOLD_HEAD_FAMILY",
    "OTHER_JOINT_OCCUPIERS",
)


def draw(rng, n, spec):
    year, council, country, working, rate, pension = spec
    method = rng.choice(["flag", "rent"] + ["interest"] * (country == "ENGLAND"))
    limits = working[0] if isinstance(working, tuple) else E26[0]
    if working is None and isinstance(pension, tuple):
        limits = pension[0]

    def pay():
        v = rng.choice(limits)
        return rng.choice([0, 0, 90, -40, v - 0.01, v, v, v + 0.01, rng.randint(100, 900)])

    tags = set()
    people, units, fams = {}, {}, []
    hosts = rng.choice([1, 2, 2, 2, 3])
    rows = []  # every person, with what the sum by hand needs
    for f in range(hosts):
        student = hosts > 1 and rng.random() < 0.22 and working is not None
        couple = rng.random() < 0.4
        old = not student and (
            (working is None and country == "ENGLAND") or (pension and rng.random() < 0.22)
        )
        both = rng.random() < 0.5
        spouse = couple and not student and method != "rent" and rng.random() < 0.45
        fam = dict(
            f=f, old=bool(old), couple=couple, host=True, claims=rng.random() > 0.08,
            blind=rng.random() < 0.08, lives=ALL, rent=method == "rent" or rng.random() < 0.3,
        )
        for j in range(1 + couple):
            rows.append(dict(f=f, role="owner", j=j, age=(71 if old else 38) + j, liable=True,
                             student=student and (j == 0 or both), spouse=spouse and j == 1,
                             pay=0, hours=0))
        if rng.random() < 0.3:
            w = pay()
            rows.append(dict(f=f, role="child", j=0, age=rng.choice([20, 25, 40]), liable=False,
                             student=rng.random() < 0.1, pay=w, hours=35 if w else 0))
            if rng.random() < 0.35:
                fam["lives"] = OTHER if f else HEAD
        if rng.random() < (0.5 if student else 0.12):
            rows.append(dict(f=f, role="leaver", j=0, age=18, liable=False, student=False,
                             training=country == "SCOTLAND" and year >= 2022 or rng.random() < 0.3,
                             pay=0, hours=0))
        fams.append(fam)
    # Sometimes the household head's family has no interest in the home.
    guest_head = hosts > 1 and method != "rent" and rng.random() < 0.12
    if guest_head:
        for r in rows:
            if r["f"] == 0:
                r.update(liable=False, spouse=False)
        fams[0].update(host=False, lives=ALL, rent=False)
    for g in range(rng.choice([0, 1, 1, 1, 2])):
        f = len(fams)
        kind = rng.choice(["single", "single", "couple", "lodger", "lodger", "relative", "sharer"])
        if kind == "sharer" and method == "rent" or guest_head and kind != "couple":
            kind = "single"
        w = pay()
        hours = rng.choice([35, 35, 16, 15.9]) if w else 0
        fams.append(dict(f=f, old=False, couple=kind == "couple", host=False, claims=True,
                         blind=False, lives=ALL if guest_head else rng.choice([ALL, ALL, ALL, HEAD, OTHER]),
                         rent=kind == "sharer", kind=kind))
        rows.append(dict(f=f, role="guest", j=0, age=rng.choice([18, 30]), liable=False, student=rng.random() < 0.08,
                         pay=w, hours=hours, lodger=kind == "lodger", relative=kind == "relative",
                         disregard=rng.random() < 0.06))
        if kind == "couple":
            w = pay()
            rows.append(dict(f=f, role="guest", j=1, age=31, liable=False, student=False, pay=w, hours=35 if w else 0))
        elif rng.random() < 0.15:
            w = pay()
            rows.append(dict(f=f, role="child", j=0, age=22, liable=False, student=False, pay=w, hours=35 if w else 0))
    bill = rng.choice([0, 260, 900, 1800, 2345.67, 4000])

    # The entries.
    for fam in fams:
        units[f"u{n}_{fam['f']}"] = dict(
            members=[], is_married=fam["couple"], would_claim_uc=False, would_claim_pc=False,
            would_claim_child_benefit=False, would_claim_council_tax_reduction=fam["claims"],
            non_dependant_normally_resides_with=fam["lives"],
            liable_for_share_of_household_rent=bool(fam["rent"] and fam["f"]),
        )
    for i, r in enumerate(rows):
        name = f"p{n}_{i}"
        fact = dict(
            age=r["age"], is_household_head=i == 0,
            is_claimant_or_partner=r["role"] in ("owner", "guest"),
            employment_income=round(max(r["pay"], 0) * 52, 2),
            self_employment_income=min(r["pay"], 0) * 52,
            weekly_hours=r["hours"], in_HE=bool(r["student"]),
            current_education="TERTIARY" if r["student"] else "NOT_IN_EDUCATION",
            is_before_child_benefit_terminal_date=r["role"] == "leaver",
            is_in_approved_training=bool(r.get("training")),
            is_blind=fams[r["f"]]["blind"] and r["role"] == "owner" and r["j"] == 0,
            has_other_council_tax_discount_disregard=bool(r.get("disregard")),
            pays_rent_to_householder=bool(r.get("lodger") or r.get("relative")),
            householder_rent_agreement_type="COMMERCIAL" if r.get("lodger") or r.get("relative") else "UNKNOWN",
            householder_relationship="CLOSE_RELATIVE" if r.get("relative") else "NOT_CLOSE_RELATIVE" if r.get("lodger") else "UNKNOWN",
            council_tax_liable_only_as_spouse=bool(r.get("spouse")),
        )
        if method == "flag":
            fact["council_tax_reduction_liable_person"] = r["liable"]
        if method == "interest":
            fact["council_tax_resident_interest"] = (
                "FREEHOLDER" if r["liable"] and not r.get("spouse") else "RESIDENT_ONLY"
            )
            if r.get("spouse") and rng.random() < 0.3:
                fact["council_tax_liable_only_as_spouse"] = False
                tags.add("spouse not entered")
        people[name] = fact
        units[f"u{n}_{r['f']}"]["members"].append(name)
    return dict(n=n, spec=spec, people=people, units=units, fams=fams, rows=rows, bill=bill,
                method=method, tags=tags)


def by_hand(h, scales):
    year, council, country, working, rate, pension = h["spec"]
    working = scales.get((year, working), working) if isinstance(working, str) else working
    pension = scales.get((year, pension), pension) if isinstance(pension, str) else pension
    fams, rows = h["fams"], h["rows"]
    owners = [r for r in rows if r["liable"]]
    host_fams = {r["f"] for r in owners}

    def lives_with(f):
        where = fams[f]["lives"]
        if where == ALL or len(host_fams) == 1 or host_fams <= {0}:
            return set(host_fams)
        return host_fams & {0} if where == HEAD else host_fams - {0}

    def scheme(f):
        old = fams[f]["old"]
        return old, council == "NEWHAM" and not old, council == "OXFORD" and not old

    def shut_out(r):  # a student outside their own family's scheme
        return r["student"] and not scheme(r["f"])[1]

    claimants = {r["f"] for r in owners if not shut_out(r)}
    if len(host_fams) == 1 and any(shut_out(r) for r in owners):
        h["tags"].add("student liable alone")
    awards, cuts = [], []
    for f, fam in enumerate(fams):
        old, newham, oxford = scheme(f)
        scale = pension if old else working
        if f not in claimants or scale is None or country == "NORTHERN_IRELAND":
            awards.append(0.0), cuts.append(0.0)
            continue
        mine = [r for r in owners if r["f"] == f]

        def parts(group, cut):
            group = [r for r in group if newham or not r["student"]]
            if {r["f"] for r in group} <= {f}:
                return 1
            own = [r for r in group if r["f"] == f]
            if oxford:
                return len(group) - (len(own) - 1)
            if cut:
                group = [r for r in group if not r.get("spouse")]
            return len(group)

        def weekly(who):
            income = sum(max(r["pay"], 0) for r in who)
            best = 0.0
            for r in who:
                if r["student"] or r.get("disregard"):
                    continue
                band = sum(income >= t - 1e-9 for t in scale[0]) if r["hours"] >= 16 else 0
                best = max(best, scale[1][band])
            return best

        total = 0.0
        groups = {}
        for r in rows:
            if r["liable"]:
                continue
            alone = r["role"] in ("child", "leaver")
            groups.setdefault((r["f"], r["role"] if alone else "couple"), []).append(r)
        for (g, role), who in groups.items():
            live = lives_with(g)
            if who[0].get("lodger"):
                live = live - {0}
            if f not in live:
                continue
            if role == "leaver":
                if g == f:
                    continue
                if country == "SCOTLAND" and not old and year >= 2022 and who[0]["training"]:
                    continue
                live = live - {g}
                if g in claimants:
                    h["tags"].add("claiming family's leaver")
            total += 52 * weekly(who) / parts([r for r in owners if r["f"] in live], True)
        if fam["blind"]:
            total = 0.0
        cuts.append(total)
        share = h["bill"] / parts(owners, False) * (1 if old else rate)
        awards.append(max(0.0, share - total) * fam["claims"])
    if country == "ENGLAND" and sum(awards) > h["bill"]:
        old = sum(a for a, x in zip(awards, fams) if x["old"])
        young = sum(awards) - old
        if young:
            awards = [a if x["old"] else a * max(0, h["bill"] - old) / young for a, x in zip(awards, fams)]
    return awards, cuts


def homes(count=945):
    rng = random.Random(20261228)
    return [draw(rng, n, SETS[n % len(SETS)]) for n in range(count)]


def run():
    import numpy as np
    from policyengine_uk import CountryTaxBenefitSystem, Simulation

    system = CountryTaxBenefitSystem()
    every = homes()
    result = {"homes": [None] * len(every), "scales": []}
    for year, key in sorted({(s[0], x) for s in SETS for x in (s[3], s[5]) if isinstance(x, str)}):
        la = system.parameters(str(year)).gov.local_authorities
        p = {"S": lambda: la.scotland, "W": lambda: la.wales, "E": lambda: la.england, "M": lambda: la.merton}[key]().council_tax_reduction
        p = (p.pensioners if key == "E" else p).non_dep_deduction.amount
        result["scales"].append([year, key, [float(x) for x in p.thresholds[1:]], [float(x) for x in p.amounts]])
    for year, method in sorted({(h["spec"][0], h["method"]) for h in every}):
        chosen = [h for h in every if (h["spec"][0], h["method"]) == (year, method)]
        dated = lambda facts: {k: v if k == "members" else {str(year): v} for k, v in facts.items() if k == "members" or k in system.variables}
        people, units, houses = {}, {}, {}
        for h in chosen:
            people.update({k: dated(v) for k, v in h["people"].items()})
            units.update({k: dated(v) for k, v in h["units"].items()})
            houses[f"h{h['n']}"] = dated(dict(members=list(h["people"]), country=h["spec"][2], local_authority=h["spec"][1], council_tax=h["bill"], savings=0))
        try:
            sim = Simulation(situation={"people": people, "benunits": units, "households": houses})
            award = np.asarray(sim.calculate("simulated_council_tax_reduction_benunit", year))
            hb = np.asarray(sim.calculate("housing_benefit", year))
            cut = {c: np.asarray(sim.calculate(f"{c}council_tax_reduction_non_dep_deductions", year)) for c in ["", "merton_", "newham_", "oxford_", "westminster_", "kingston_upon_thames_"]}
        except Exception as error:
            result.setdefault("stops", []).append([year, method, repr(error)[:200]])
            continue
        place = {name: i for i, name in enumerate(units)}
        for h in chosen:
            local = h["spec"][1].lower() + "_"
            cuts = [cut["" if fam["old"] or local not in cut else local] for fam in h["fams"]]
            result["homes"][h["n"]] = [[float(award[place[u]]) for u in h["units"]], [float(c[place[u]]) for c, u in zip(cuts, h["units"])], [float(hb[place[u]]) for u in h["units"]]]
    with open(sys.argv[1], "w") as f:
        json.dump(result, f)


if __name__ == "__main__":
    run()
