"""Throwaway reader's table: ages with a fraction, made-up people only."""
import hashlib, random
import numpy as np, pytest
from policyengine_uk import Simulation
from policyengine_uk.system import system

NATIONS = ["ENGLAND", "SCOTLAND", "WALES", "NORTHERN_IRELAND"]
FLAGS = ["minimum_wage_category", "age_18_64", "age_over_64"]


def band(age, apprentice):
    if apprentice: return "APPRENTICE"
    whole = int(age // 1)
    return ("UNDER_18" if whole < 18 else "BETWEEN_18_20" if whole < 21 else "BETWEEN_21_22" if whole < 23
            else "BETWEEN_23_24" if whole < 25 else "OVER_24")


def test_every_eighth():
    ages = [i / 8 for i in range(0, 8 * 105)] + [17.99, 18.01, 20.01, 20.99, 22.01, 22.99, 24.01, 24.99, 64.01, 64.99, 65.01]
    rows = []
    for year in (2015, 2016, 2017, 2020, 2021, 2023, 2024, 2026, 2029, 2033):
        s = {"people": {}, "benunits": {}, "households": {}}
        kinds = []
        for i, a in enumerate(ages):
            app, first = [(False, False), (True, False), (True, True), (False, True)][i % 4 if i % 5 == 0 else 0]
            kinds.append((a, app and (a < 19 or first)))
            s["people"][f"p{i}"] = {"age": {year: a}, "is_apprentice": {year: app}, "is_in_first_year_of_apprenticeship": {year: first}}
            s["benunits"][f"b{i}"] = {"members": [f"p{i}"]}
            s["households"][f"h{i}"] = {"members": [f"p{i}"], "country": {year: NATIONS[i % 4]}}
        sim = Simulation(situation=s)
        cat = sim.calculate("minimum_wage_category", year)
        cat = [str(getattr(c, "name", c)).split(".")[-1] for c in (cat.decode() if hasattr(cat, "decode") else cat)]
        work = np.asarray(sim.calculate("age_18_64", year)).astype(bool); old = np.asarray(sim.calculate("age_over_64", year)).astype(bool)
        wage = np.asarray(sim.calculate("minimum_wage", year), dtype=float)
        bad = [[k[0] for k, c in zip(kinds, cat) if c != band(*k)],
               [k[0] for k, w in zip(kinds, work) if w != (18 <= int(k[0]) <= 64)],
               [k[0] for k, w in zip(kinds, old) if w != (int(k[0]) >= 65)]]
        both = int((work & old).sum()); gap = int((~work & ~old & (np.array(ages) >= 18)).sum())
        rates = {}
        for c, w in zip(cat, wage): rates.setdefault(c, set()).add(round(w, 2))
        rows.append(f"{year} n={len(ages)} wrong: band {len(bad[0])} {bad[0][:6]} 18-64 {len(bad[1])} {bad[1][:4]} over64 {len(bad[2])} {bad[2][:3]} both {both} neither {gap} rates "
                    + " ".join(f"{k[-5:]}:{sorted(v)}" for k, v in sorted(rates.items())))
    pytest.fail("\n".join(["TABLE ages"] + rows), pytrace=False)


def test_homes():
    """Whole model: the same homes with ages entered with a fraction or as years and months, with a reform."""
    out = [v for v in ("household_net_income", "gov_tax", "gov_spending", "universal_credit", "tax_free_childcare", "extended_childcare_entitlement",
           "income_tax", "national_insurance", "housing_benefit", "pension_credit", "council_tax_benefit", "state_pension", "child_benefit", "income_support", "minimum_wage") if v in system.variables]
    rows = [" ".join(out)]
    for reform in (None, {"gov.hmrc.income_tax.allowances.personal_allowance.amount": 10_000}):
        for year in (2015, 2018, 2021, 2024, 2026, 2030):
            r = random.Random(year); s = {"people": {}, "benunits": {}, "households": {}}
            for h in range(120):
                mem = []
                for f in range(r.choice([1, 1, 2])):
                    fam = []
                    for a in range(r.choice([1, 2])):
                        p = f"p{h}_{f}_{a}"; fam.append(p)
                        s["people"][p] = {"age": {year: r.choice([17.5, 18.5, 20.5, 21, 22.75, 24.25, 25, 40.5, 64, 64.5, 65, 65.5, 70.25])},
                            "employment_income": {year: r.choice([0, 0, 7000, 9000, 12570, 30000])}, "self_employment_income": {year: r.choice([0, 0, -3000, 5000])},
                            "weekly_hours": {year: r.choice([0, 16, 30])} }
                    for c in range(r.choice([0, 1, 2])):
                        p = f"c{h}_{f}_{c}"; fam.append(p)
                        s["people"][p] = {"age": {year: r.choice([0.5, 2.5, 3, 4.75, 9.5, 15.5])}, "childcare_expenses": {year: r.choice([0, 4000])}}
                    s["benunits"][f"b{h}_{f}"] = {"members": fam}; mem += fam
                s["households"][f"h{h}"] = {"members": mem, "country": {year: NATIONS[h % 4]}, "rent": {year: r.choice([0, 6000])}, "council_tax": {year: 1200}}
            sim = Simulation(situation=s, reform=reform)
            rows.append(f"{year} {'R' if reform else '-'} " + " ".join(hashlib.sha1((np.round(np.asarray(sim.calculate(v, year), dtype=float), 2) + 0.0).tobytes()).hexdigest()[:6] for v in out))
    pytest.fail("\n".join(["TABLE homes"] + rows), pytrace=False)
