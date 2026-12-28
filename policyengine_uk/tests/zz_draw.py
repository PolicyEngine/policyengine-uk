"""Made-up homes and their amounts worked out by hand. No model code is used for the law."""
import json
import random
import sys

# year: ESA main, under-25 assessment, support, work-related (council schemes only)
ESA = {2019: (73.10, 57.90, 38.55, 0), 2022: (77.00, 61.05, 40.60, 30.60), 2023: (84.80, 67.20, 44.70, 33.70), 2024: (90.50, 71.70, 47.70, 35.95), 2025: (92.05, 72.90, 48.50, 36.55), 2026: (95.55, 75.65, 50.35, 37.95)}
# council schemes: allowance single, couple; disability premium; enhanced premium
CTR = {2022: (77.00, 121.05, 36.20, 51.60, 17.75, 25.35), 2023: (84.80, 133.30, 39.85, 56.80, 19.55, 27.90), 2024: (90.50, 142.25, 42.50, 60.60, 20.85, 29.75), 2025: (92.05, 144.65, 43.20, 61.65, 21.20, 30.25), 2026: (95.55, 150.15, 44.85, 64.00, 22.00, 31.40)}
# Universal Credit a month: single 25+, couple, LCWRA, lower work allowance
UC = {2022: (334.91, 525.72, 354.28, 344), 2023: (368.74, 578.82, 390.06, 379), 2024: (393.45, 617.60, 416.19, 404), 2025: (400.14, 628.10, 423.27, 411), 2026: (424.90, 666.97, 429.80, 427)}
SCOT_STARTER = {2022: 14732, 2023: 14732, 2024: 14876, 2025: 15397, 2026: 16537}
SCOT_BASIC = {2022: 25688, 2023: 25688, 2024: 26561, 2025: 27491, 2026: 29526}
LONDON = {"MERTON": (1, 0.2), "KINGSTON_UPON_THAMES": (1, 0.2), "NEWHAM": (None, None)}
OUT = """esa_contrib income_tax universal_credit council_tax_reduction child_benefit student_loan_repayment
working_tax_credit child_tax_credit housing_benefit income_support carers_allowance pension_credit
winter_heating_payment household_benefits household_tax household_net_income""".split()


SDP = {2022: 69.40, 2023: 76.40, 2024: 81.50, 2025: 82.90, 2026: 86.05}


def close(ads, r):
    """Partners of about the same age."""
    if len(ads) > 1:
        ads[1]["age"] = min(max(ads[0]["age"] + r.randint(-5, 5), 26), 62)


def weeks(group, first):
    return {"s": (52 - first, 0, first), "w": (0, 52 - first, first), "a": (0, 0, 52)}[group]


def homes():
    r = random.Random(3575_1227)
    res = []

    def facts(groups="sssswwa", pensions=(0, 0, 60, 85, 87.5, 105, 112, 185, 250, 320, 400)):
        g = r.choice(groups)
        w = weeks(g, r.choice([0, 0, 13]))
        p = r.choice(pensions)
        return dict(_weeks=w, _pension=p, private_pension_income=52 * p)

    def disabled(a, chance=0.4):
        x = r.random()
        if x < chance * 0.35:
            a.update(pip_dl_category="ENHANCED", is_disabled_for_benefits=True)
        elif x < chance:
            a["is_disabled_for_benefits"] = True

    for _ in range(100):  # A: Scotland, no Universal Credit
        year = r.choice([2022, 2023, 2024, 2025, 2025, 2025, 2026, 2026])
        n = r.choice([1, 2, 2])
        ads = [{"age": r.randint(26, 62)} for _ in range(n)]
        close(ads, r)
        for i in r.choice([[0], [1], [0, 1]]) if n == 2 else [0]:
            ads[i].update(facts())
        for a in ads:
            disabled(a)
        if n == 2 and r.random() < 0.65:
            ads[r.randint(0, 1)]["is_council_tax_reduction_applicant"] = True
        res.append(dict(kind="A", year=year, nation="SCOTLAND", uc=False, adults=ads, kids=[], rent=0))
    for _ in range(40):  # B: Scotland, Universal Credit, owner
        year = r.choice([2023, 2024, 2025, 2025, 2026])
        n = r.choice([1, 1, 2])
        ads = [{"age": r.randint(26, 62)} for _ in range(n)]
        close(ads, r)
        for i in r.choice([[0], [0, 1]]) if n == 2 else [0]:
            ads[i].update(facts(pensions=(0, 0, 40, 60, 85, 105)))
            if ads[i]["_weeks"][2] < 52:
                disabled(ads[i])
        res.append(dict(kind="B", year=year, nation="SCOTLAND", uc=True, adults=ads, kids=[], rent=0))
    for _ in range(80):  # C: the three London schemes
        area = r.choice(list(LONDON))
        year = r.choice([2025, 2026])
        n = r.choice([1, 1, 2])
        ads = [{"age": r.randint(26, 62)} for _ in range(n)]
        close(ads, r)
        for i in r.choice([[0], [1], [0, 1]]) if n == 2 else [0]:
            ads[i].update(facts())
        for a in ads:
            disabled(a)
        if n == 2:
            ads[r.randint(0, 1)]["is_council_tax_reduction_applicant"] = True
        res.append(dict(kind="C", year=year, nation="ENGLAND", area=area, uc=False, adults=ads, kids=[], rent=0))
    for _ in range(60):  # D: Universal Credit in England and Wales
        year = r.choice([2023, 2024, 2025, 2025, 2026])
        n = r.choice([1, 2, 2])
        ads = [{"age": r.randint(26, 62)} for _ in range(n)]
        close(ads, r)
        ads[0].update(facts())
        if ads[0]["_weeks"][2] < 52:
            disabled(ads[0])
        if n == 2:
            ads[1]["employment_income"] = r.choice([0, 5000, 9000, 12000])
        res.append(dict(kind="D", year=year, nation=r.choice(["ENGLAND", "WALES"]), uc=True, adults=ads, kids=[], rent=r.choice([0, 7000])))
    for _ in range(30):  # E: student loans
        a = {"age": r.randint(26, 55), "student_loan_plan": "PLAN_2", "files_tax_return": True, "employment_income": r.randint(26, 48) * 1000}
        a.update(facts("ssw", (0,)))
        res.append(dict(kind="E", year=2025, nation=r.choice(["ENGLAND", "WALES", "SCOTLAND"]), uc=False, adults=[a], kids=[], rent=0))
    for _ in range(25):  # F: tax credits before April 2025
        ads = [{"age": r.randint(28, 55)}, {"age": r.randint(28, 55), "employment_income": r.choice([9000, 12000, 14200, 20000]), "hours_worked": 1600, "working_tax_credit_reported": 1, "child_tax_credit_reported": 1}]
        close(ads, r)
        ads[0].update(facts("ssww", (0, 0, 60, 105)))
        res.append(dict(kind="F", year=r.choice([2019, 2022, 2023, 2024]), nation=r.choice(["ENGLAND", "WALES"]), uc=False, adults=ads, kids=[{"age": r.randint(3, 14)} for _ in range(r.choice([1, 2]))], rent=0))
    for _ in range(25):  # G: a young person at school with an award
        y = {"age": 18, "current_education": "POST_SECONDARY"}
        y.update(facts("ssswwa", (0, 0, 0, 105, 400)))
        kids = [y] + ([{"age": r.randint(5, 14)}] if r.random() < 0.5 else [])
        res.append(dict(kind="G", year=r.choice([2025, 2026]), nation=r.choice(["ENGLAND", "SCOTLAND", "WALES"]), uc=True, adults=[{"age": r.randint(42, 58), "is_parent": True, "employment_income": r.choice([0, 12000, 24000])}], kids=kids, rent=0))
    for _ in range(40):  # N: no facts at all; reported awards, awards entered for a couple, loans, carers
        n = r.choice([1, 2])
        ads = [{"age": r.randint(26, 80), "employment_income": r.choice([0, 0, 9000, 30000])} for _ in range(n)]
        k = r.choice(["rep", "fam", "loan", "carer", "isc"])
        if k == "rep":
            ads[0]["esa_contrib_reported"] = r.choice([3000, 4786.60, 7308.60])
        if k == "loan":
            ads[0].update(student_loan_plan="PLAN_2", employment_income=40000, files_tax_return=True, esa_contrib_reported=r.choice([0, 3000]))
        if k == "carer":
            ads[0].update(care_hours=40, would_claim_carers_allowance=True, esa_contrib_reported=r.choice([0, 4000]))
        if k == "isc":
            ads[0].update(esa_contrib_reported=4000, esa_includes_support_component=False)
        h = dict(kind="N", year=r.choice([2019, 2022, 2024, 2025, 2026]), nation=r.choice(["ENGLAND", "SCOTLAND", "WALES", "NORTHERN_IRELAND"]), uc=r.random() < 0.5, adults=ads, kids=[{"age": 7}] * r.choice([0, 0, 1]), rent=r.choice([0, 7000]))
        if k == "fam" and h["year"] < 2026:
            h["esa_income"] = 5000
        if k == "isc":
            h["alone"] = True
        res.append(h)
    return res


def esa(a, year, w=None):
    """SI 2013/379 regs 62 and 67. One week's award, or the year's."""
    main, young, support, _ = ESA[year]
    half_pennies = max(round(a["_pension"] * 100) - 8500, 0)
    off = (half_pennies // 2) / 100
    rate = {"s": main + support, "w": main, "a": young if a["age"] < 25 else main}
    if w is not None:
        return max(rate[w] - off, 0)
    return sum(n * max(rate[g] - off, 0) for g, n in zip("swa", a["_weeks"]))


def group_in(a, week):
    if "_weeks" not in a:
        return None
    s, w, first = a["_weeks"]
    return "a" if week < first else "s" if s else "w" if w else "a"


def tax(income, year, nation):
    x = max(income - 12570, 0) if year > 2020 else max(income - 12500, 0)
    if nation == "SCOTLAND":
        t = 0.19 * min(x, SCOT_STARTER[year] - 12570)
        t += 0.20 * min(max(income - SCOT_STARTER[year], 0), SCOT_BASIC[year] - SCOT_STARTER[year])
        t += 0.21 * min(max(income - SCOT_BASIC[year], 0), 43662 - SCOT_BASIC[year])
        return t + 0.42 * max(income - 43662, 0)
    return 0.2 * min(x, 37700) + 0.4 * max(x - 37700, 0)


def law(h, stated=False):
    """What the law gives, for the results that can be worked out by hand."""
    year, ads, kind = h["year"], h["adults"], h["kind"]
    res = {}
    everyone = ads + h["kids"]
    if kind == "N":
        return res
    award = [esa(a, year) if "_weeks" in a else 0 for a in everyone]
    res["esa_contrib"] = sum(award)
    gross = [a.get("employment_income", 0) + a.get("private_pension_income", 0) + e for a, e in zip(everyone, award)]
    if year in SCOT_STARTER or h["nation"] != "SCOTLAND":
        taxes = [tax(g, year, h["nation"]) for g in gross]
        res["income_tax"] = sum(taxes)
    couple = len(ads) > 1
    if kind in "BD":
        single, pair, health, allowance = UC[year]
        main_s = [(a["_weeks"][0] / 52 if not stated else a["_weeks"][0] > 0) if "_weeks" in a else 0 for a in ads]
        lcw = any("_weeks" in a and a["_weeks"][2] < 52 for a in ads)
        m = pair if couple else single
        # A support award of 39 weeks brings the element for nine months.
        element = 12 * health * max(main_s)
        # Work allowance (lower rate with housing costs, the higher one without).
        higher = {2022: 573, 2023: 631, 2024: 673, 2025: 684, 2026: 710}[year]
        wa = 12 * (allowance if h["rent"] else higher) if lcw else 0
        pay = sum(a.get("employment_income", 0) for a in ads)
        other = sum(a.get("private_pension_income", 0) for a in ads) + sum(award)
        res["universal_credit"] = max(12 * m + element + h["rent"] - 0.55 * max(pay - wa, 0) - other, 0)
    if kind in "ABC":
        ps, pc, ds, dc, es, ec = CTR[year]
        allowance, dp, edp = (pc, dc, ec) if couple else (ps, ds, es)
        named = [i for i, a in enumerate(ads) if a.get("is_council_tax_reduction_applicant")] or list(range(len(ads)))
        due = any(a.get("is_disabled_for_benefits") for a in ads)
        high = any("pip_dl_category" in a for a in ads)
        # Severe disability premium: everyone in the couple, or the single person, gets PIP.
        severe = len(ads) * SDP[year] * all("pip_dl_category" in a for a in ads)
        comp = {"s": ESA[year][2], "w": ESA[year][3]}
        if stated and kind in "AB":
            comp["w"] = 0
        best = 0
        for me in named:
            total = 0
            for week in range(52):
                now = [group_in(a, week) for a in ads]
                if stated and kind == "C":
                    # The London schemes: one group for the year, and only a paid award.
                    now = [group_in(a, 51) if "_weeks" in a and esa(a, year) > 0 else None for a in ads]
                looked = now if h["uc"] else [now[me]]
                # Limited capability, or treated as having it in the assessment phase.
                premium = due and not any(g in (("s", "w") if kind == "C" else "s") for g in looked if g) if stated else due and not any(looked)
                amount = allowance + severe + premium * dp + (high or "s" in looked) * edp
                if not premium:
                    rest = [comp.get(g, 0) for i, g in enumerate(now) if i != me]
                    if stated and kind == "A" and now[me] == "w":
                        rest = [0]
                    own = comp.get(now[me], 0)
                    amount += max([own] + rest) if h["uc"] or not own else own
                total += amount
            best = max(best, total)
        # SSI 2021/249 reg 57: Scotland counts unearned income gross, and of Universal Credit
        # only the amounts for children. The London schemes leave out the tax.
        income = sum(gross) - (0 if kind in 'AB' else sum(taxes))
        share, taper = {"NEWHAM": {2025: (0.8, 0.25), 2026: (0.7, 0.2)}[year] if year > 2024 else None, "MERTON": (1, 0.2), "KINGSTON_UPON_THAMES": (1, 0.2)}.get(h.get("area"), (1, 0.2))
        if h.get("area") == "NEWHAM":
            taper = 0.25
        res["council_tax_reduction"] = max(share * 1500 - taper * max(income - best, 0), 0)
        res["_amount"] = best
    if kind == "E":
        res["student_loan_repayment"] = 0.09 * max(ads[0]["employment_income"] - 28470, 0)
    if kind == "G":
        eldest, more = {2025: (26.05, 17.25), 2026: (27.05, 17.90)}[year]
        n = len(h["kids"]) - (award[1] > 0)
        res["child_benefit"] = 52 * (eldest * (n > 0) + more * max(n - 1, 0))
    return res


def simulate(year, chosen, mode):
    from policyengine_uk import Simulation

    s = {"people": {}, "benunits": {}, "households": {}}
    for n, h in chosen:
        names = []
        for i, p in enumerate(h["adults"] + h["kids"]):
            name = f"p{n}_{i}"
            names.append(name)
            v = {k: x for k, x in p.items() if k[0] != "_"}
            v["would_claim_marriage_allowance"] = False
            if "_weeks" in p and mode in ("on", "off"):
                v.update(esa_contrib_use_assessed_award=mode == "on", esa_contrib_assessed_conditions_met=True, esa_contrib_assessed_support_group_weeks=p["_weeks"][0], esa_contrib_assessed_work_related_group_weeks=p["_weeks"][1], esa_contrib_assessed_assessment_phase_weeks=p["_weeks"][2], esa_contrib_assessed_weekly_pension=p["_pension"])
            if "_weeks" in p and mode == "rep":
                v["esa_contrib_reported"] = esa(p, year)
            s["people"][name] = {k: {year: x} for k, x in v.items()}
        s["benunits"][f"b{n}"] = {"members": names, "would_claim_uc": {year: h["uc"]}, "would_claim_council_tax_reduction": {year: True}, "would_claim_WTC": {year: True}, "would_claim_CTC": {year: True}, "would_claim_child_benefit": {year: True}, **({"esa_income": {year: h["esa_income"]}} if "esa_income" in h else {})}
        area = h.get("area")
        s["households"][f"h{n}"] = {"members": names, "country": {year: h["nation"]}, "council_tax": {year: 1500}, "rent": {year: h["rent"]}, "tenure_type": {year: "RENT_FROM_COUNCIL" if h["rent"] else "OWNED_OUTRIGHT"}, "savings": {year: 0}, **({"region": {year: "LONDON"}, "local_authority": {year: area}} if area else {})}
    return Simulation(situation=s)


def main(mode, out):
    import policyengine_uk

    hs = homes()
    res = {"_file": policyengine_uk.__file__}
    names = OUT + ["council_tax_reduction_working_age_applicable_amount"]
    for year in sorted({h["year"] for h in hs}):
        # A supplied group for one family changes every other one, so those stand apart.
        for apart in (False, True):
            chosen = [(n, h) for n, h in enumerate(hs) if h["year"] == year and bool(h.get("alone")) == apart]
            if not chosen:
                continue
            sim = simulate(year, chosen, mode)
            for v in names:
                for (n, _), x in zip(chosen, sim.calculate(v, year, map_to="household").tolist()):
                    res.setdefault(str(n), {})[v] = float(x)
    json.dump(res, open(out, "w"))


if __name__ == "__main__":
    main(*sys.argv[1:])
