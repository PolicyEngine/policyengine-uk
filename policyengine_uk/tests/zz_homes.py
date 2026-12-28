"""300 made-up homes. usage: zz_homes.py MODE OUT, MODE: base, off, on, own."""
import json
import random
import sys

RATES = {2019: (73.10, 57.90, 38.55), 2022: (77.00, 61.05, 40.60), 2023: (84.80, 67.20, 44.70), 2024: (90.50, 71.70, 47.70), 2025: (92.05, 72.90, 48.50), 2026: (95.55, 75.65, 50.35)}
OUT = """esa_contrib income_tax universal_credit council_tax_reduction housing_benefit child_benefit
pension_credit tax_credits income_support carers_allowance student_loan_repayment winter_heating_payment
tax_free_childcare targeted_childcare_entitlement household_benefits household_tax household_net_income""".split()
CURRENT, PREVIOUS, RELEVANT, APPLICABLE = (f"tax_credits_{x}_income" for x in ("current_year", "previous_year", "relevant", "applicable"))
FAMILY = [CURRENT, RELEVANT, APPLICABLE, "working_tax_credit", "child_tax_credit", "best_start_foods_qualifying_benefit"]


def tax_credit_home(r, n):
    """A home of one or two families with an award in a tax credit year."""
    year = r.choice([2019, 2023, 2024])
    alone = n >= 186
    fams = []
    for _ in range(1 if alone or r.random() < 0.6 else 2):
        p = r.choice([0, 0, 0, 0, 60, 105, 400])
        g = r.choice(["s", "s", "w", "a"])
        first = r.choice([0, 0, 13])
        sick = {"age": r.randint(27, 60), "_weeks": {"s": (52 - first, 0, first), "w": (0, 52 - first, first), "a": (0, 0, 52)}[g], "_pension": p, "private_pension_income": 52 * p}
        if p == 0 and g == "s" and r.random() < 0.35:
            sick["esa_contrib_reported"] = 3_000
        adults = [sick]
        if r.random() < 0.75:
            adults.append({"age": min(max(sick["age"] + r.randint(-6, 6), 27), 62), "employment_income": r.randint(3, 27) * 1_000, "hours_worked": 1_600, "working_tax_credit_reported": 1})
        kids = [{"age": r.randint(8, 15)} for _ in range(r.choice([1, 1, 2]) if len(adults) == 1 else r.choice([0, 1, 2]))]
        if kids:
            sick["child_tax_credit_reported"] = 1
        around = 52 * p + sum(a.get("employment_income", 0) for a in adults)
        entry = {}
        k = r.random()
        if k < 0.6:
            entry[PREVIOUS] = r.choice([0, around, around, around + 3_000, around + 9_000, max(around - 2_000, 0)])
        elif k < 0.7:
            entry[PREVIOUS] = -1
        if alone:
            entry[[CURRENT, RELEVANT, APPLICABLE][n % 3]] = r.randint(5, 20) * 1_000
        fams.append(dict(adults=adults, kids=kids, entry=entry))
    return dict(year=year, nation=r.choice(["ENGLAND", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]), uc=False, rent=r.choice([0, 0, 7_000]), kind=True, tax=True, alone=alone, fams=fams, adults=sum((f["adults"] for f in fams), []), kids=sum((f["kids"] for f in fams), []))


def homes():
    r = random.Random(35750)
    res = []
    for n in range(300):
        if 100 <= n < 200:
            res.append(tax_credit_home(r, n))
            continue
        kind = n < 100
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
        entry = {} if r.random() < 0.5 or year > 2024 else {PREVIOUS: r.randint(0, 30) * 1_000}
        res.append(dict(year=year, nation=nation, uc=uc, adults=adults, kids=kids, rent=rent, kind=kind, tax=False, alone=False, fams=[dict(adults=adults, kids=kids, entry=entry)]))
    return res


def own_award(a, year):
    """Reg 62 and 67, by hand: weeks x (rate - half the pension over £85)."""
    main, young, support = RATES[year]
    off = int(round(50 * max(a["_pension"] - 85, 0), 6)) / 100
    return sum(w * max(rate - off, 0) for w, rate in zip(a["_weeks"], (main + support, main, main if a["age"] >= 25 else young)))


def relevant(fam, year):
    """TCA 2002 s.7(3) by hand for a family with an award, for the tax credit homes.
    Pay, pensions above £300, and the award; the reported one if last year's
    income is not entered. £2,500 either way from 2016-17."""
    e = fam["entry"]
    if RELEVANT in e:
        return e[RELEVANT]
    last = e.get(PREVIOUS, -1)
    now = max(sum(a.get("private_pension_income", 0) for a in fam["adults"]) - 300, 0)
    now += sum(a.get("employment_income", 0) for a in fam["adults"])
    for a in fam["adults"]:
        if "_weeks" in a:
            now += own_award(a, year) if last >= 0 else a.get("esa_contrib_reported", 0)
    now = e.get(CURRENT, now)
    if last < 0:
        return now
    if now > last:
        return max(last, now - 2_500)
    return min(last, now + 2_500)


def simulate(year, chosen, mode, base=None, incomes=None):
    from policyengine_uk import Simulation

    s = {"people": {}, "benunits": {}, "households": {}}
    for n, h in chosen:
        everyone = []
        for f, fam in enumerate(h["fams"]):
            names = []
            for i, p in enumerate(fam["adults"] + fam["kids"]):
                name = f"p{n}_{f}_{i}"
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
            entry = dict(fam["entry"])
            if mode == "own":
                entry[RELEVANT] = incomes[f"b{n}_{f}"]
            s["benunits"][f"b{n}_{f}"] = {"members": names, "would_claim_uc": {year: h["uc"]}, "would_claim_council_tax_reduction": {year: True}, **({"would_claim_WTC": {year: True}, "would_claim_CTC": {year: True}} if h["tax"] else {}), **{k: {year: x} for k, x in entry.items()}}
            everyone += names
        merton = h["nation"] == "MERTON"
        s["households"][f"h{n}"] = {"members": everyone, "country": {year: "ENGLAND" if merton else h["nation"]}, "council_tax": {year: 1500}, "rent": {year: h["rent"]}, "tenure_type": {year: "RENT_FROM_COUNCIL" if h["rent"] else "OWNED_OUTRIGHT"}, "savings": {year: 0}, **({"region": {year: "LONDON"}, "local_authority": {year: "MERTON"}} if merton else {})}
    return Simulation(situation=s)


def main(mode, out):
    import policyengine_uk

    hs = homes()
    res = {"_file": policyengine_uk.__file__}
    groups = []
    for year in RATES:
        together = [(n, h) for n, h in enumerate(hs) if h["year"] == year and (mode != "own" or h["kind"])]
        groups.append((year, [(n, h) for n, h in together if not h["alone"]]))
        groups += [(year, [(n, h)]) for n, h in together if h["alone"]]
    for year, chosen in groups:
        base = incomes = None
        units = [(f"b{n}_{f}", n, h, fam) for n, h in chosen for f, fam in enumerate(h["fams"])]
        if mode == "own":
            b = simulate(year, chosen, "base")
            names = [f"p{n}_{f}_{i}" for n, h in chosen for f, fam in enumerate(h["fams"]) for i in range(len(fam["adults"] + fam["kids"]))]
            cols = [b.calculate(v, year).tolist() for v in ("uc_limited_capability_for_WRA", "uc_limited_capability_for_work", "esa_includes_support_component")]
            base = {name: [bool(c[i]) for c in cols] for i, name in enumerate(names)}
            # By hand. The other homes have no entry or need no comparison: kind homes
            # there have pay, pensions, the award and the report only.
            incomes = {u: relevant(fam, year) for (u, n, h, fam) in units}
        sim = simulate(year, chosen, mode, base, incomes)
        for v in OUT + ["council_tax_reduction_working_age_applicable_amount", "council_tax_reduction_working_age_applicable_income", "council_tax_reduction_working_age_has_universal_credit"]:
            values = sim.calculate(v, year, map_to="household").tolist()
            for (n, _), x in zip(chosen, values):
                res.setdefault(str(n), {})[v] = float(x)
        for v in FAMILY:
            for (u, n, _, _), x in zip(units, sim.calculate(v, year).tolist()):
                res[str(n)].setdefault("fam_" + v, []).append(float(x))
    json.dump(res, open(out, "w"))


if __name__ == "__main__":
    main(*sys.argv[1:])
