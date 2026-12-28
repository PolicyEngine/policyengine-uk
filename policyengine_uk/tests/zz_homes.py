"""300 made-up homes with and without Guardian's Allowance facts. usage: zz_homes.py MODE OUT, MODE: base, off, on."""
import json
import random
import sys

RATE = {2019: None, 2024: 21.75, 2025: 22.10, 2026: 22.95, 2027: 23.75}
CB = {2024: (25.60, 16.95), 2025: (26.05, 17.25), 2026: (27.05, 17.90)}
HB_EDGES = {2024: (176, 256, 334, 445, 554), 2025: (183, 266, 348, 463, 577), 2026: (192, 279, 365, 485, 605)}
OUT = """guardians_allowance universal_credit uc_deductions uc_benefit_cap_reduction_after_floor
northern_ireland_benefit_cap_payment housing_benefit housing_benefit_benefit_cap_reduction
council_tax_benefit wales_childcare_offer pension_credit child_benefit income_support tax_credits
income_tax CB_HITC national_insurance state_pension carers_allowance esa_income jsa_income
oxford_council_tax_reduction_universal_credit_income student_loan_repayment winter_fuel_allowance
council_tax domestic_rates household_benefits household_tax hbai_benefits household_net_income
hbai_household_net_income gov_spending tax_free_childcare free_school_meals scottish_child_payment
warm_home_discount cost_of_living_support_payment household_market_income""".split()


def homes():
    r = random.Random(2869)
    res = []
    for n in range(300):
        h = dict(year=r.choice([2024, 2025, 2026]), region=r.choice(["NORTH_WEST", "NORTH_WEST", "LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]), unit={}, home={}, other=None, savings=0)
        ga = {}  # person: (entitled, weeks, cash if entered)
        weeks = r.choice([52, 52, 52, 26, 104, 0])
        if n < 90:  # Universal Credit, many above the cap
            h["cat"] = "uc"
            couple = r.random() < 0.5
            adults = [{"age": r.randint(28, 55)} for _ in range(1 + couple)]
            if r.random() < 0.25:
                adults[0].update(employment_income=4_000, hours_worked=400)
            kids = [{"age": r.randint(4, 6)} for _ in range(r.choice([1, 2, 2, 3, 4]) if h["year"] == 2026 else r.choice([1, 2, 2]))]
            h["rent"] = r.choice([4_000, 9_000, 12_000, 16_000])
            h["unit"]["would_claim_uc"] = True
            who = r.choice([0, 0, 1]) if couple else 0
            if couple and r.random() < 0.2:
                adults[1]["uc_is_ineligible_partner"] = True
                who = r.choice([0, 1, 1])
            ga[who] = [True, weeks, None]
            if couple and r.random() < 0.25:  # the spouse is paid
                ga[1 - who] = [False, 0, "all"]
        elif n < 140:  # Housing Benefit, many above the cap
            h["cat"] = "hb"
            h["year"] = r.choice([2019, 2024, 2025])
            couple = r.random() < 0.3
            adults = [{"age": r.randint(28, 55), "housing_benefit_reported": 1, "income_support_reported": 1, "is_parent": True, **({"child_tax_credit_reported": 1} if h["year"] < 2025 else {})}]
            if couple:
                adults.append({"age": r.randint(28, 55)})
            kids = [{"age": r.randint(4, 6)} for _ in range(r.choice([1, 2, 3, 4]))]
            who = 0
            if r.random() < 0.3:
                kids.insert(0, {"age": 17, "current_education": r.choice(["UPPER_SECONDARY", "NOT_IN_EDUCATION"])})
                who = len(adults)
            elif couple:
                who = r.choice([0, 1])
            h["rent"] = r.choice([9_000, 14_000, 18_000, 22_000])
            h["unit"]["would_claim_uc"] = False
            ga[who] = [True, weeks, None]
        elif n < 210:  # a pension-age claimant with a grown-up lodging family member
            h["cat"] = "nondep"
            adults = [{"age": r.randint(70, 85), "state_pension": 9_000, "housing_benefit_reported": 1}]
            kids = []
            h["rent"] = 8_000
            h["unit"].update(would_claim_uc=False, would_claim_pc=True)
            y = h["year"]
            children = r.choice([0, 1, 1, 2])
            family = (CB[y][0] * (children > 0) + CB[y][1] * (children > 1))
            edge = r.choice(HB_EDGES[y])
            week = edge - r.uniform(0, 30) if r.random() < 0.7 else r.uniform(60, 600)
            pay = max(round((week - family) * 52), 1_000)
            weeks = r.choice([52, 52, 26, 104])
            h["other"] = dict(adults=[{"age": 40, "employment_income": pay, "hours_worked": 1_820}], kids=[{"age": 5} for _ in range(children)])
            ga["other"] = [True, weeks, None]
        elif n < 240:  # the Childcare Offer for Wales
            h.update(cat="wales", region="WALES", rent=0)
            couple = r.random() < 0.5
            adults = [{"age": 35, "employment_income": r.randint(98_200, 100_300), "hours_worked": 1_820}]
            if couple:
                adults.append({"age": 36, "employment_income": r.choice([20_000, 30_000, 99_500]), "hours_worked": 1_820})
            kids = [{"age": 3}]
            h["unit"].update(would_claim_uc=False, child_benefit_opts_out=True)
            ga[r.choice([0, 0, 1]) if couple else 0] = [True, weeks, None]
        elif n < 270:  # Oxford's Council Tax Reduction with Universal Credit
            h.update(cat="oxford", region="SOUTH_EAST", year=r.choice([2025, 2026]), rent=r.choice([7_000, 9_000, 11_000]))
            h["home"]["local_authority"] = "OXFORD"
            adults = [{"age": r.randint(28, 55), "employment_income": r.choice([0, 6_000, 10_000, 14_000, 18_000]), "hours_worked": 1_000} for _ in range(r.choice([1, 2]))]
            if len(adults) == 2:
                adults[1].update(employment_income=0, hours_worked=0)
            kids = [{"age": r.randint(4, 6)} for _ in range(r.choice([1, 2]))]
            h["unit"]["would_claim_uc"] = True
            ga[0] = [True, weeks, None]
        else:  # tax, the Child Benefit charge, Pension Credit, student loans
            h.update(cat="plain", year=r.choice([2024, 2025, 2026, 2027]), rent=0)
            h["unit"]["would_claim_uc"] = False
            kids = [{"age": 8}]
            if r.random() < 0.5:
                adults = [{"age": 40, "employment_income": r.randint(20, 130) * 1_000, "hours_worked": 1_820, **({"student_loan_plan": "PLAN_2"} if r.random() < 0.4 else {})}]
            else:
                adults = [{"age": r.randint(68, 80), "state_pension": r.choice([5_000, 9_000, 12_000]), "private_pension_income": r.choice([0, 0, 3_000, 40_000])}]
                h["unit"]["would_claim_pc"] = True
            ga[0] = [True, weeks, None]
        direct = h["year"] == 2019 or any(v[2] for v in ga.values()) or r.random() < 0.2
        if direct:
            full = round(weeks * (RATE[h["year"]] or 17.60) * r.choice([1, 1, 0.8]), 2)
            for v in ga.values():
                v[2] = full if v[2] == "all" or not any(w[2] == "all" for w in ga.values()) else 0
        if n % 5 == 0:
            ga = {}
        h.update(adults=adults, kids=kids, ga=ga, direct=direct)
        res.append(h)
    return res


def cash(h):
    """Weeks times the weekly rate, or the amount entered: by person."""
    return {k: (v[2] if h["direct"] else round(v[1] * RATE[h["year"]], 2)) for k, v in h["ga"].items()}


def simulate(year, chosen, on, direct):
    from policyengine_uk import Simulation

    s = {"people": {}, "benunits": {}, "households": {}}
    for n, h in chosen:
        everyone = []
        fams = [("", h["adults"], h["kids"], h["unit"])]
        if h["other"]:
            fams.append(("o", h["other"]["adults"], h["other"]["kids"], {"would_claim_uc": False}))
        for tag, adults, kids, unit in fams:
            names = []
            for i, p in enumerate(adults + kids):
                name = f"p{n}{tag}_{i}"
                names.append(name)
                v = dict(p)
                if not tag and i == 0:
                    v["is_household_head"] = True
                v["is_claimant_or_partner"] = i < len(adults)  # couples 20 or more years apart too
                if on:
                    fact = h["ga"].get("other" if tag and i == 0 else i if not tag else None)
                    if fact:
                        v.update(is_entitled_to_guardians_allowance=fact[0], guardians_allowance_full_rate_child_weeks=fact[1])
                    if direct:
                        v["guardians_allowance"] = fact[2] if fact else 0
                s["people"][name] = {k: {year: x} for k, x in v.items()}
            s["benunits"][f"b{n}{tag}"] = {"members": names, **{k: {year: x} for k, x in {"would_claim_council_tax_reduction": True, "would_claim_child_benefit": True, **unit}.items()}}
            everyone += names
        s["households"][f"h{n}"] = {"members": everyone, "region": {year: h["region"]}, "council_tax": {year: 0 if h["region"] == "NORTHERN_IRELAND" else 1_800}, "rent": {year: h["rent"]}, "tenure_type": {year: "RENT_FROM_COUNCIL" if h["rent"] else "OWNED_OUTRIGHT"}, "savings": {year: 0}, **{k: {year: x} for k, x in h["home"].items()}}
    return Simulation(situation=s)


def main(mode, out):
    import policyengine_uk

    hs = homes()
    res = {"_file": policyengine_uk.__file__}
    for year in RATE:
        for direct in (False, True):
            chosen = [(n, h) for n, h in enumerate(hs) if h["year"] == year and h["direct"] == direct]
            if not chosen:
                continue
            sim = simulate(year, chosen, mode == "on", direct)
            for v in OUT:
                if v not in sim.tax_benefit_system.variables:
                    values = [0.0] * len(chosen)
                else:
                    values = sim.calculate(v, year, map_to="household").tolist()
                for (n, _), x in zip(chosen, values):
                    res.setdefault(str(n), {})[v] = float(x)
    json.dump(res, open(out, "w"))


if __name__ == "__main__":
    main(*sys.argv[1:])
