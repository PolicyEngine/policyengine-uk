"""300 made-up homes. usage: zz_homes.py MODE OUT, MODE: base, off, on, own."""
import json
import random
import sys

RATES = {2019: (73.10, 57.90, 38.55), 2022: (77.00, 61.05, 40.60), 2025: (92.05, 72.90, 48.50), 2026: (95.55, 75.65, 50.35)}
OUT = """esa_contrib income_tax universal_credit council_tax_reduction housing_benefit child_benefit
pension_credit tax_credits income_support carers_allowance student_loan_repayment winter_heating_payment
tax_free_childcare household_benefits household_tax household_net_income""".split()


def homes():
    r = random.Random(35750)
    res = []
    for n in range(300):
        kind = n < 150
        year = r.choice([2025] * 5 + [2026] * 3 + [2022, 2019])
        nation = r.choice(["SCOTLAND"] * 3 + ["ENGLAND", "MERTON", "WALES"]) if kind else r.choice(["SCOTLAND", "ENGLAND", "MERTON", "WALES", "NORTHERN_IRELAND"])
        couple = r.random() < 0.5
        adults = []
        for i in range(2 if couple else 1):
            a = {"age": r.randint(44, 63) if couple else r.randint(27, 63)}
            if r.random() < 0.35:
                a["is_disabled_for_benefits"] = True
            if r.random() < 0.15:
                a.update(pip_dl_category="ENHANCED", is_disabled_for_benefits=True)
            adults.append(a)
        if kind:
            for i in ([0], [1], [0, 1])[r.choice([0, 0, 1, 2])] if couple else [0]:
                group = r.choice(["s"] * 5 + ["w", "w", "a"])
                first = r.choice([0, 0, 13])
                weeks = {"s": (52 - first, 0, first), "w": (0, 52 - first, first), "a": (0, 0, 52)}[group]
                p = r.choice([0, 0, 0, 60, 105, 185, 400])
                adults[i].update(_weeks=weeks, _pension=p, private_pension_income=52 * p)
                if p == 0 and group == "s" and r.random() < 0.3:
                    adults[i]["esa_contrib_reported"] = 3_000
            if couple and "_weeks" not in adults[0]:
                adults[0]["employment_income"] = r.choice([0, 6_000, 14_000, 24_000])
            if couple and "_weeks" not in adults[1]:
                adults[1]["employment_income"] = r.choice([0, 6_000, 14_000, 24_000])
        else:
            for a in adults:
                k = r.choice(["pay", "pay", "esa", "none", "old", "care", "loan"])
                if k == "pay":
                    a["employment_income"] = r.randint(2, 60) * 1_000
                elif k == "esa":
                    a["esa_contrib_reported"] = r.choice([2_000, 4_786.60, 7_308.60])
                elif k == "old":
                    a.update(age=r.randint(67, 85), state_pension=r.choice([9_000, 11_500]))
                elif k == "care":
                    a.update(care_hours=40, would_claim_carers_allowance=True)
                elif k == "loan":
                    a.update(student_loan_plan="PLAN_2", employment_income=38_000, files_tax_return=True, esa_contrib_reported=r.choice([0, 3_000]))
        if couple and nation == "SCOTLAND" and r.random() < 0.6:
            adults[r.randint(0, 1)]["is_council_tax_reduction_applicant"] = True
        kids = [{"age": r.randint(1, 15)} for _ in range(r.choice([0, 0, 0, 1, 2]))]
        uc = r.random() < 0.4
        rent = r.choice([0, 7_000, 12_000])
        if not uc and year < 2026 and nation != "NORTHERN_IRELAND" and r.random() < 0.6:
            if rent:
                adults[0]["housing_benefit_reported"] = 1
            if kids and year < 2025:
                adults[0]["child_tax_credit_reported"] = 1
        res.append(dict(year=year, nation=nation, uc=uc, adults=adults, kids=kids, rent=rent, kind=kind))
    return res


def own_award(a, year):
    """Reg 62 and 67, by hand: weeks x (rate - half the pension over £85)."""
    main, young, support = RATES[year]
    off = int(round(50 * max(a["_pension"] - 85, 0), 6)) / 100
    return sum(w * max(rate - off, 0) for w, rate in zip(a["_weeks"], (main + support, main, main if a["age"] >= 25 else young)))


def simulate(year, chosen, mode, base=None):
    from policyengine_uk import Simulation

    s = {"people": {}, "benunits": {}, "households": {}}
    for n, h in chosen:
        names = []
        for i, p in enumerate(h["adults"] + h["kids"]):
            name = f"p{n}_{i}"
            names.append(name)
            v = {k: x for k, x in p.items() if k[0] != "_"}
            if "_weeks" in p and mode in ("on", "off"):
                v.update(
                    esa_contrib_use_assessed_award=mode == "on",
                    esa_contrib_assessed_conditions_met=True,
                    esa_contrib_assessed_support_group_weeks=p["_weeks"][0],
                    esa_contrib_assessed_work_related_group_weeks=p["_weeks"][1],
                    esa_contrib_assessed_assessment_phase_weeks=p["_weeks"][2],
                    esa_contrib_assessed_weekly_pension=p["_pension"],
                )
            if mode == "own":
                lcwra, lcw, group = base[name]
                if "_weeks" in p:
                    v["esa_contrib_reported"] = own_award(p, year)
                    w = p["_weeks"]
                    group = w[0] > 0
                    lcwra = w[0] > 0
                    lcw = lcw or w[0] + w[1] > 0
                v.update(uc_limited_capability_for_WRA=lcwra, uc_limited_capability_for_work=lcw, esa_includes_support_component=group)
            s["people"][name] = {k: {year: x} for k, x in v.items()}
        s["benunits"][f"b{n}"] = {"members": names, "would_claim_uc": {year: h["uc"]}, "would_claim_council_tax_reduction": {year: True}}
        merton = h["nation"] == "MERTON"
        s["households"][f"h{n}"] = {"members": names, "country": {year: "ENGLAND" if merton else h["nation"]}, "council_tax": {year: 1500}, "rent": {year: h["rent"]}, "tenure_type": {year: "RENT_FROM_COUNCIL" if h["rent"] else "OWNED_OUTRIGHT"}, "savings": {year: 0}, **({"region": {year: "LONDON"}, "local_authority": {year: "MERTON"}} if merton else {})}
    return Simulation(situation=s)


def main(mode, out):
    import policyengine_uk

    hs = homes()
    res = {"_file": policyengine_uk.__file__}
    for year in RATES:
        chosen = [(n, h) for n, h in enumerate(hs) if h["year"] == year and (mode != "own" or h["kind"])]
        base = None
        if mode == "own":
            b = simulate(year, chosen, "base")
            names = [f"p{n}_{i}" for n, h in chosen for i in range(len(h["adults"] + h["kids"]))]
            cols = [b.calculate(v, year).tolist() for v in ("uc_limited_capability_for_WRA", "uc_limited_capability_for_work", "esa_includes_support_component")]
            base = {name: [bool(c[i]) for c in cols] for i, name in enumerate(names)}
        sim = simulate(year, chosen, mode, base)
        for v in OUT + ["council_tax_reduction_working_age_applicable_amount", "council_tax_reduction_working_age_applicable_income", "council_tax_reduction_working_age_has_universal_credit"]:
            values = sim.calculate(v, year, map_to="household").tolist()
            for (n, _), x in zip(chosen, values):
                res.setdefault(str(n), {})[v] = float(x)
    json.dump(res, open(out, "w"))


if __name__ == "__main__":
    main(*sys.argv[1:])
