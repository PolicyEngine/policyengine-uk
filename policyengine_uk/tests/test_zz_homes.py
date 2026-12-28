"""Made-up homes, printed for comparison between versions. Not for the pull request."""
import base64, json, random, zlib

YEARS = list(range(2015, 2028))
NATIONS = ["LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]
OUT = ["sda", "household_net_income", "pension_credit", "housing_benefit", "income_support",
       "carers_allowance", "carer_support_payment", "tax_free_childcare", "universal_credit",
       "council_tax_benefit", "extended_childcare_entitlement", "working_tax_credit"]
SPELLS = {"incapacity_benefit": (40, 250, 52), "maternity_allowance": (60, 194, 39), "jsa_contrib": (55, 95, 26),
          "esa_contrib": (60, 146, 52), "widowed_parents_allowance": (30, 155, 52), "war_widows_pension": (20, 314, 52)}


def begins(year, r):
    """Date of birth and the month (0 = April) in which State Pension age falls."""
    if year in (2021, 2022, 2023, 2024, 2025):
        k = r.randint(1, 11); m = (3 + k) % 12 + 1
        y = year - 66 + (1 if m < 4 else 0)
        return y * 10000 + m * 100 + 6, k
    if year == 2026:
        m = r.randint(4, 9); return 19600006 + m * 100, 2 * m - 3 - 4
    return None, None


def homes():
    r = random.Random(3430); out = []
    for i in range(13 * 56):
        year = YEARS[i % 13]; nation = NATIONS[(i // 13) % 4]; kind = "OYNSSTTCFZ"[(i // 52) % 10] if True else ""
        p = {"sda_reported": 1}; spells = {}; other = []; entry = r.random() < 0.5
        if kind == "O":  # old State Pension all year
            w = round(r.uniform(15, 110), 2); p.update(age=78, state_pension_reported=round(w * 52, 2)); spells["state_pension"] = (w, 0, 52)
            if r.random() < 0.5: p["private_pension_income"] = round(r.uniform(0, 6000), 2)
        elif kind == "Y" and year >= 2022:  # new State Pension all year
            w = round(r.uniform(40, 185), 2); p.update(age=70, gender="MALE", state_pension_reported=round(w * 52, 2)); spells["state_pension"] = (w, 0, 52)
        elif kind == "N" and begins(year, random.Random(1))[0]:  # it starts this year
            dob, k = begins(year, r); w = round(r.uniform(60, 340 if r.random() < 0.3 else 180), 2); weeks = 52 * (12 - k) / 12
            age = 66 if k <= 6 else 65
            if year == 2026: age = 66
            p.update(age=age, date_of_birth=dob, state_pension_reported=round(w * weeks, 2)); spells["state_pension"] = (w, 52 - weeks, weeks); entry = False
        elif kind in "SYNT":  # one spell (S), or two (T)
            p["age"] = r.randint(30, 60)
            for name in r.sample(sorted(SPELLS), 2 if kind == "T" else 1):
                lo, hi, longest = SPELLS[name]; w = round(r.uniform(lo, hi), 2)
                n = longest if r.random() < 0.35 else r.randint(2, longest); s = r.randint(0, 52 - n)
                p[name] = round(w * n, 2); spells[name] = (w, s, n)
                if name == "war_widows_pension" and r.random() < 0.5: p["war_widows_pension_weeks"] = n
        elif kind == "C":  # a carer
            p.update(age=r.randint(40, 60), care_hours=40)
            name = r.choice(sorted(SPELLS)); lo, hi, longest = SPELLS[name]; w = round(r.uniform(lo, hi), 2); n = r.randint(5, longest)
            p[name] = round(w * n, 2); spells[name] = (w, 0, n)
            if name == "war_widows_pension": p["war_widows_pension_weeks"] = n
        elif kind == "F":  # a family with a worker and a child
            p.update(age=45); w = round(r.uniform(60, 200), 2); p["war_widows_pension"] = round(w * 52, 2); spells["war_widows_pension"] = (w, 0, 52)
            other = [{"age": 44, "employment_income": r.choice([0, 9000, 22000])}, {"age": 3, "childcare_expenses": 5000}]
        else:  # nothing overlaps, or no report, or a negative amount
            p.update(age=r.choice([50, 72])); c = i % 4
            if c == 0: p["iidb"] = 3000
            if c == 1: p["sda_reported"] = 0; p["incapacity_benefit"] = 4000
            if c == 2: p["incapacity_benefit"] = -2000
            if c == 3: p["sda_reported"] = -1
        if entry and spells:
            covered = set()
            for w, s, n in spells.values(): covered |= set(range(s, s + n)) if isinstance(s, int) else set()
            if covered: p["sda_overlapping_benefit_weeks"] = len(covered)
        out.append(dict(i=i, year=year, nation=nation, kind=kind, people=[p, *other], spells=spells,
                        rent=round(r.choice([0, 0, 4000, 6500]), 2)))
    return out


def test_homes():
    import numpy as np, pytest
    from policyengine_uk import Simulation
    rows = []; allhomes = homes()
    new = None
    for year in YEARS:
        hs = [h for h in allhomes if h["year"] == year]
        people, units, houses, first = {}, {}, {}, []
        for h in hs:
            names = [f"p{h['i']}_{j}" for j in range(len(h["people"]))]; first.append(len(people))
            for n, q in zip(names, h["people"]): people[n] = {k: {year: v} for k, v in NAMES(q)}
            units[f"b{h['i']}"] = {"members": names}
            houses[f"h{h['i']}"] = {"members": names, "region": {year: h["nation"]}, "rent": {year: h["rent"]}, "council_tax": {year: 1200}}
        sim = Simulation(situation={"people": people, "benunits": units, "households": houses})
        cols = [np.asarray(sim.calculate(v, year))[first] if v == "sda" else np.asarray(sim.calculate(v, year, map_to="household")) for v in OUT]
        rows += [[h["i"], *[int(round(float(c[k]) * 100)) for c in cols]] for k, h in enumerate(hs)]
    text = base64.b64encode(zlib.compress(json.dumps(rows, separators=(",", ":")).encode(), 9)).decode()
    parts = [text[k:k + 380] for k in range(0, len(text), 380)]
    pytest.fail("\n".join([f"HOMES {len(rows)} {len(parts)}"] + [f"Z{k:03d}:{x}" for k, x in enumerate(parts)]), pytrace=False)


def NAMES(q):
    from policyengine_uk.system import system
    for k, v in q.items():
        if k == "war_widows_pension_weeks" and k not in system.variables:
            k = "sda_war_widows_pension_weeks"
        if k in system.variables:
            yield k, v
