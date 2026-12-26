"""Throwaway reader tables. Not for merging."""
import hashlib
import importlib.util
from collections import Counter
from pathlib import Path
from random import Random
import numpy as np
import pytest
from policyengine_uk import Simulation

spec = importlib.util.spec_from_file_location("zz_reader_tools", Path(__file__).with_name("zz_reader_tools.py"))
T = importlib.util.module_from_spec(spec)
spec.loader.exec_module(T)
ELEMENT = T.ELEMENT
ELECTION = "is_elected_couple_carer"


HERE = importlib.util.find_spec("policyengine_uk.variables.household.demographic." + ELECTION) is not None


def draw(r):
    kind = r.choice(["old", "mixed", "work", "work", "work"])
    if kind == "old":
        ages = (r.choice([67, 70, 80]), r.choice([67, 72]))
    elif kind == "mixed":
        ages = (r.choice([67, 70, 75]), r.choice([40, 55, 60, 64]))
    else:
        y = r.choice([19, 24, 35, 50, 60])
        ages = (y + r.choice([0, 0, 0, 1, 3, 5]), y)
    couple = []
    for age in ages:
        p = dict(age=age, care_hours=r.choice([35, 35, 35, 35, 35, 20]), would_claim_carers_allowance=r.random() < 0.85,
                 is_disabled_for_benefits=r.random() < 0.4,
                 employment_income_before_lsr=r.choice([0, 0, 0, 0, 3000, 5400, 9000, 10590, 24000]) if age < 67 else 0,
                 self_employment_income=r.choice([0, 0, 0, 0, 0, 4000, -1500]) if age < 67 else 0,
                 private_pension_income=r.choice([0, 0, 0, 3000, 18000]) if age >= 58 else 0,
                 state_pension=r.choice([2000, 9000, 11500]) if age >= 67 else 0,
                 esa_contrib=r.choice([0, 0, 0, 4500, 7000]) if age < 66 else 0,
                 qualifies_for_apprentice_minimum_wage=age < 25 and r.random() < 0.4,
                 carers_allowance_reported=r.choice([0] * 9 + [2000]), savings_interest_income=r.choice([0, 0, 0, 50]), capital_gains_before_response=r.choice([0, 0, 0, 0, 40000]))
        if r.random() < 0.15:
            p.update(property_rental_income=2000, property_income=1900, property_finance_costs=950)
        p["esa_includes_support_component"] = r.random() < 0.7
        p["hours_worked"] = r.choice([300, 700, 1200]) if p["employment_income_before_lsr"] or p["self_employment_income"] else 0
        couple.append(p)
    kids = [dict(age=9, dla_sc_category="HIGHER")] if r.random() < 0.4 else []
    if r.random() < 0.35 and min(ages) < 60:
        kids.append(dict(age=r.choice([1, 3, 4])))
    return dict(couple=couple, kids=kids, head=r.random() < 0.5, claims=r.random() < 0.7, other=r.choice([0, 0, 0, 20000]),
                region=r.choice(["NORTH_WEST", "LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]), rent=r.choice([0, 5000, 9000]))


BASE = dict(care_hours=0, would_claim_carers_allowance=False, is_disabled_for_benefits=False, employment_income_before_lsr=0, self_employment_income=0, hours_worked=0, private_pension_income=0, state_pension=0, esa_contrib=0, qualifies_for_apprentice_minimum_wage=False, dla_sc_category="NONE", carers_allowance_reported=0, esa_includes_support_component=True, savings_interest_income=0, capital_gains_before_response=0, property_rental_income=0, property_income=0, property_finance_costs=0)


def build(homes, year, group, same=None):
    s = {"people": {}, "benunits": {}, "households": {}}
    for i, h in enumerate(homes):
        for rev in (0, 1):
            t = f"{i}_{rev}"
            people = [(f"a{t}", h["couple"][0]), (f"b{t}", h["couple"][1])] + [(f"k{n}_{t}", k) for n, k in enumerate(h["kids"])]
            for j, (name, facts) in enumerate(people):
                facts = {**BASE, **facts, "is_claimant_or_partner": j < 2}
                if group:
                    facts["is_benunit_head"] = j == (0 if h["head"] else 1)
                people[j] = (name, facts)
            if rev:
                people = people[::-1]
            for name, facts in people:
                s["people"][name] = {k: {year: v} for k, v in facts.items()}
            ids = [n for n, _ in people]
            s["benunits"][f"u{t}"] = {"members": ids, "would_claim_uc": {year: h["claims"]}, **({} if same is None else {"partners_care_for_same_severely_disabled_person": {year: same}})}
            every = list(ids)
            if h["other"]:
                o = f"o{t}"
                facts = {**BASE, "age": 45, "employment_income_before_lsr": h["other"], "is_claimant_or_partner": True}
                if group:
                    facts["is_benunit_head"] = True
                s["people"][o] = {k: {year: v} for k, v in facts.items()}
                s["benunits"][f"v{t}"] = {"members": [o]}
                every.append(o)
            s["households"][f"h{t}"] = {"members": every, "region": {year: h["region"]}, "rent": {year: h["rent"]}, "tenure_type": {year: "RENT_FROM_COUNCIL"}}
    return s


HOME = ["household_net_income", "extended_childcare_entitlement", "household_tax", "universal_credit"]
PERSON = ["carers_allowance", "carer_support_payment", "is_entitled_to_carer_benefit", ELEMENT, "uc_limited_capability_for_WRA"]


def results(s, year, which):
    sim = Simulation(situation=s)
    if which in ("first", "last"):
        sim.set_input(ELECTION, year, np.array([n.startswith("a" if which == "first" else "b") for n in s["people"]]))
    with T.rules(sim, which):
        out = {}
        for v in HOME:
            a = np.asarray(sim.calculate(v, year, map_to="household"), dtype=float)
            assert len(a) == len(s["households"]), v
            out[v] = dict(zip(s["households"], a.round(2).tolist()))
        for v in PERSON:
            out[v] = dict(zip(s["people"], np.asarray(sim.calculate(v, year), dtype=float).round(2).tolist()))
    return out


def draw_more(r):
    """As draw, with the inputs it leaves out: young partners barred by education, partners outside the claim."""
    h = draw(r)
    if r.random() < 0.5:
        h["region"] = "SCOTLAND"
    for p in h["couple"]:
        if p["age"] <= 24 or r.random() < 0.15:
            p["is_barred_from_carer_support_payment_by_education"] = r.random() < 0.5
            if p["age"] <= 24:
                p["age"] = r.choice([18, 19, 19])
    if r.random() < 0.2:
        h["couple"][r.randrange(2)]["uc_is_ineligible_partner"] = True
    return h


@pytest.mark.parametrize("same", [None, True, "more"])
@pytest.mark.parametrize("part", range(4))
def test_table(part, same):
    more, same = same == "more", None if same == "more" else same
    if more:
        BASE.update(is_barred_from_carer_support_payment_by_education=False, uc_is_ineligible_partner=False)
    c, rows, lo, hi, dig = Counter(), [], Counter(), Counter(), hashlib.sha256()
    for year in range(2015 + part, 2031, 4):
        r = Random(4471 + year)
        homes = [(draw_more if more else draw)(r) for _ in range(60)]
        for group in (0, 1):
            s = build(homes, year, group, same)
            res = {m: results(s, year, m) for m in (("main", "here") if HERE else ("main",))}
            if not HERE:
                dig.update(repr(res["main"]).encode())
                continue
            moved = [i for i in range(len(homes)) if any(True or abs(res["main"][HOME[0]][f"h{i}_{r_}"] - res["here"][HOME[0]][f"h{i}_{r_}"]) > 0.02 for r_ in (0, 1))]
            c["homes"] += 0
            if moved:
                few = build([homes[i] for i in moved], year, group, same)
                for m in ("first", "last"):
                    x = results(few, year, m)
                    e = "a" if m == "first" else "b"
                    def ok(k):
                        # nobody has it, or the elected one does, or the element in a paid award
                        return x[PERSON[2]][e + k] or (x[ELEMENT][e + k] and x[HOME[3]]["h" + k] > 0) or not year > 2015
                    res[m] = {HOME[0]: {f"h{i}_{r_}": x[HOME[0]][f"h{j}_{r_}"] if ok(f"{j}_{r_}") else -1e9 for j, i in enumerate(moved) for r_ in (0, 1)}}
            dig.update(repr(res["main"]).encode())
            for i, h in enumerate(homes):
                c["homes"] += 1
                for m in ("main", "here"):
                    x = res[m]
                    if any(x[v][f"{p}{i}_0"] != x[v][f"{p}{i}_1"] for v in PERSON[2:4] for p in "ab"):
                        c[f"order moves holder, {m}, g{group}"] += 1
                    if abs(x[HOME[0]][f"h{i}_0"] - x[HOME[0]][f"h{i}_1"]) > 0.02:
                        c[f"order moves income, {m}, g{group}"] += 1
                for rev in (0, 1):
                    t = f"{i}_{rev}"
                    a, b = res["main"], res["here"]
                    d = {v: round(b[v][f"h{t}"] - a[v][f"h{t}"], 2) for v in HOME}
                    n = d[HOME[0]]
                    who = lambda x, v: "".join(p for p in "ab" if x[v][p + t])
                    ent = PERSON[2]
                    lim = who(b, PERSON[4])
                    best = round(max(res[m][HOME[0]][f"h{t}"] for m in ("first", "last")) - b[HOME[0]][f"h{t}"], 2) if i in moved else 0
                    f = [{k: v for k, v in p.items() if v not in (0, False) and k not in ("care_hours", "would_claim_carers_allowance", "hours_worked", "esa_includes_support_component")} for p in h["couple"]]
                    f = [{**x, **({"nosup": 1} if not p["esa_includes_support_component"] else {})} for x, p in zip(f, h["couple"])]
                    short = " | ".join(" ".join(f"{k[:8]}={v}" for k, v in p.items()) for p in f)
                    text = f"{n} best+{best} {year} g{group} r{rev} {h['region'][:5]}{h['region'][-3:]} head={'ab'[not h['head']]} uc={int(h['claims'])} rent{h['rent']} o{h['other']} kids={[k['age'] for k in h['kids']]} {short} lim={lim} ent {who(a, ent)}>{who(b, ent)} el {who(a, ELEMENT)}>{who(b, ELEMENT)} cc{d[HOME[1]]} uc{d[HOME[3]]} now{b[HOME[3]][f'h{t}']} tax{d[HOME[2]]}"
                    kind = "same holder of benefit" if who(a, ent) == who(b, ent) else "benefit moved"
                    kind += ", el " + ("same" if who(a, ELEMENT) == who(b, ELEMENT) else "lost" if not who(b, ELEMENT) else "moved")
                    steady = all(a[v][f"{p}{i}_0"] == a[v][f"{p}{i}_1"] for v in PERSON[2:4] for p in "ab")
                    if kind != "same holder of benefit, el same" and abs(n) <= 0.02 and steady:
                        c["even, moved from what main gives in both orders"] += 1
                        if same is None:
                            rows.append((n - 10**5, "STEADY " + text))
                    if kind != "same holder of benefit, el same" or abs(n) > 0.02:
                        c[f"{kind}, g{group}, {'loses' if n < -0.02 else 'gains' if n > 0.02 else 'even'}"] += 1
                    if n < -0.02:
                        avoid = best > 0.02
                        c[f"loses g{group}, {'another election is better' if avoid else 'best lawful election'}"] += 1
                        if not avoid:
                            rows.append((n - 10**7, "LAWFUL " + text))
                    if best > 0.02:
                        one = sum(p["carers_allowance_reported"] > 0 for p in h["couple"]) == 1
                        c[f"not best election g{group}{' reported' if one else ''}"] += 1
                        if not one:
                            rows.append((n - 10**6, text))
                    if n > 0.02:
                        c[f"gains g{group}"] += 1
                    lo[year], hi[year] = min(lo[year], n), max(hi[year], n)
    rows.sort()
    c[f"range {dict(lo)} {dict(hi)}"] = 0
    text = [f"TABLE {part} same={same} more={more} main {dig.hexdigest()[:16]}"] + [f"{k}: {v}" for k, v in sorted(c.items())]
    text = [" ; ".join(text[k : k + 4]) for k in range(0, len(text), 4)]
    seen, keep = set(), []
    for n, x in rows:
        k = x.split(" head=")[1]
        if k not in seen:
            seen.add(k)
            keep.append(x)
    pytest.fail("\n".join(text + keep[:14]), pytrace=False)


MORE = HOME + PERSON + ["income_tax", "pension_credit", "housing_benefit", "council_tax_benefit", "income_support", "esa_income", "tax_free_childcare", "marginal_tax_rate", "hbai_household_net_income", "uc_carer_element", "uc_LCWRA_element"]


@pytest.mark.parametrize("part", range(4))
def test_nothing_shared(part):
    """Couples who care for different people, one carer in a couple, and no carers: main's figures to the bit."""
    dig, dig2, bad, n = hashlib.sha256(), hashlib.sha256(), [], 0
    for year in range(2015 + part, 2031, 4):
        r = Random(77 + year)
        homes = [draw(r) for _ in range(60)]
        for k, h in enumerate(homes):
            if k % 3 == 1:
                h["couple"][1].update(care_hours=20, carers_allowance_reported=0)
            if k % 3 == 2:
                for p in h["couple"]:
                    p.update(care_hours=0, carers_allowance_reported=0)
        for same in (False, None):
            s = build(homes if same is False else [h for k, h in enumerate(homes) if k % 3], year, 0, same)
            out = {}
            for m in ("main", "here") if HERE else ("main",):
                sim = Simulation(situation=s)
                with T.rules(sim, m):
                    out[m] = [np.asarray(sim.calculate(v, year)) for v in MORE]
            n += len(s["households"])
            for v, a in zip(MORE, out["main"]):
                dig.update(a.tobytes())
            import policyengine_uk.utils.couple_carer_award as cc
            if "here" not in out:
                out["here"] = [np.asarray(Simulation(situation=s).calculate(v, year)) for v in ()]
                sim = Simulation(situation=s)
                out["here"] = [np.asarray(sim.calculate(v, year)) for v in MORE]
            for a in out["here"]:
                dig2.update(a.tobytes())
            if True:
                bad += [(year, same, v, int((a != b).sum()), float(np.abs(a.astype(float) - b.astype(float)).max())) for v, a, b in zip(MORE, out["main"], out["here"]) if a.tobytes() != b.tobytes()]
    pytest.fail(f"SHARED {part} homes {n} main {dig.hexdigest()[:16]} here {dig2.hexdigest()[:16]} moved {bad[:12]}", pytrace=False)


def test_probe():
    from policyengine_uk.programs import budget_variables_in_effect
    BASE.update(is_barred_from_carer_support_payment_by_education=False, uc_is_ineligible_partner=False)
    year = 2022
    r = Random(4471 + year)
    homes = [draw_more(r) for _ in range(60)]
    s = build(homes, year, 0, None)
    a, b = results(s, year, "main"), results(s, year, "here")
    bad = sorted({int(h[1:].split("_")[0]) for h in s["households"] if b[HOME[0]][h] < a[HOME[0]][h] - 0.02})
    few = build([homes[i] for i in bad], year, 0, None)
    out = [str(homes[bad[0]])]
    sims = []
    for which in ("main", "here"):
        sim = Simulation(situation=few)
        with T.rules(sim, which):
            names = [n for k in ("benefit", "tax") for n in budget_variables_in_effect(k, sim.tax_benefit_system.parameters(year))]
            names += ["uc_housing_costs_element", "uc_non_dep_deductions", "uc_carer_element", "universal_credit_pre_benefit_cap", "council_tax_benefit"]
            sims.append({n: np.asarray(sim.calculate(n, year)).astype(float).round(2).tolist() for n in dict.fromkeys(names)})
    out += [f"{n}: {sims[0][n]} > {sims[1][n]}" for n in sims[0] if sims[0][n] != sims[1][n]]
    pytest.fail("\n".join(out + [str(list(few["benunits"])), str(list(few["people"]))]), pytrace=False)
