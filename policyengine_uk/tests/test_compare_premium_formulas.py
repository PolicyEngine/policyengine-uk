"""Compare three versions of the pensioner severe disability premium."""

from collections import Counter
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.tax_benefit_system import system

NAME = "council_tax_reduction_pensioner_severe_disability_premium"
AA = "would_receive_aa_or_dla_care_but_for_hospital_stay"
PIP = "would_receive_pip_adp_padp_or_scottish_adult_dla_but_for_hospital_stay"
CARED = "is_cared_for_by_carer_benefit_recipient"
STOPPED_CARER = "would_be_cared_for_by_carer_benefit_recipient_but_for_hospital_stay"
LIABLE = "council_tax_reduction_liable_person"
NAMED = "is_council_tax_reduction_applicant"
N = 450


def with_formula(kind):
    clone = system.clone()
    if kind != "new":
        space = {}
        text = (Path(__file__).parent / f"premium_formula_{kind}.txt").read_text()
        exec(compile(text, kind, "exec"), space)
        clone.replace_variable(space[NAME])
    return clone


def simulate(kind, situation):
    base = with_formula(kind)
    with patch(
        "policyengine_uk.simulation.CountryTaxBenefitSystem", side_effect=base.clone
    ):
        return Simulation(situation=situation)


def draw(rng, mode):
    """mode: "plain" enters neither liability nor an applicant."""
    ages = [int(rng.integers(68, 84)), int(rng.integers(50, 84))]
    if ages[0] - ages[1] > 15:
        ages[0] = ages[1] + 15
    if rng.random() < 0.05:
        ages[1] = 17
    if rng.random() < 0.5:
        ages.reverse()
    c = dict(
        ages=ages,
        country=str(rng.choice(["ENGLAND", "WALES", "SCOTLAND"], p=[0.4, 0.4, 0.2])),
        benefit=[str(x) for x in rng.choice(["paid", "stopped", "none"], 2, p=[0.55, 0.38, 0.07])],
        carer=[str(x) for x in rng.choice(["none", "paid", "stopped"], 2, p=[0.55, 0.15, 0.3])],
        enhanced=[bool(x) for x in rng.random(2) < 0.5],
        pension=[int(x) for x in rng.choice([9_000, 14_000, 18_000], 2)],
        resident=str(rng.choice(["no", "disabled", "able", "tenant"], p=[0.7, 0.1, 0.1, 0.1])),
        elder=int(rng.choice([0, 0, 0, 0, 0, 0, 0, 0, 0, 90, 55])),
        liable=None,
        named=(False, False),
        interests=None,
    )
    if rng.random() < 0.15:  # no hospital input
        c["benefit"] = ["paid" if b == "stopped" else b for b in c["benefit"]]
        c["carer"] = ["paid" if b == "stopped" else b for b in c["carer"]]
    if mode == "entered":
        k = rng.integers(0, 10)
        if k:
            c["liable"] = [(True, True), (True, False), (False, True)][k % 3] if k < 9 else (False, False)
        c["named"] = [(False, False), (True, False), (False, True), (True, True)][rng.integers(0, 4)]
    if mode == "facts":
        c["country"], c["elder"], c["resident"] = "ENGLAND", 0, "no"
        c["interests"] = [
            (str(rng.choice(["FREEHOLDER", "FREEHOLDER", "RESIDENT_ONLY"])),
             str(rng.choice(["NOT_DISREGARDED", "SEVERELY_MENTALLY_IMPAIRED", "STUDENTS_ETC"], p=[0.5, 0.3, 0.2])))
            for _ in range(2)
        ]
    return c


def build(couples, year):
    people, benunits, households, order = {}, {}, {}, []
    for i, c in enumerate(couples):
        members = []
        for k in range(2):
            age = c["ages"][k]
            person = dict(
                age=age,
                is_hbai_adult=True,
                is_claimant_or_partner=True,
                private_pension_income=c["pension"][k] if age > 17 else 0,
            )
            person[CARED] = c["carer"][k] == "paid"
            person[STOPPED_CARER] = c["carer"][k] == "stopped"
            old = age >= 67
            if c["benefit"][k] == "paid":
                if old:
                    person["aa_category"] = "HIGHER"
                else:
                    person["pip_dl_category"] = "ENHANCED" if c["enhanced"][k] else "STANDARD"
            elif c["benefit"][k] == "stopped":
                person[AA if old else PIP] = True
            if c["liable"] is not None:
                person[LIABLE] = c["liable"][k]
            if any(c["named"]):
                person[NAMED] = c["named"][k]
            if c["interests"]:
                person["council_tax_resident_interest"] = c["interests"][k][0]
                person["council_tax_liability_disregard_category"] = c["interests"][k][1]
            name = f"p{i}_{k}"
            people[name] = {v: {year: x} for v, x in person.items()}
            members.append(name)
        if c["elder"]:
            name = f"e{i}"
            facts = dict(age=c["elder"], is_hbai_adult=True, is_claimant_or_partner=False,
                         is_household_head=True, private_pension_income=9_000)
            facts[CARED] = False
            people[name] = {v: {year: x} for v, x in facts.items()}
            members.append(name)
        benunits[f"b{i}"] = {"members": members, "would_claim_uc": {year: False}}
        home = list(members)
        if c["resident"] != "no":
            name = f"r{i}"
            facts = {"age": 40, CARED: False}
            if c["resident"] == "disabled":
                facts["pip_dl_category"] = "ENHANCED"
            people[name] = {v: {year: x} for v, x in facts.items()}
            benunits[f"rb{i}"] = {"members": [name], "would_claim_uc": {year: False}}
            if c["resident"] == "tenant":
                benunits[f"rb{i}"]["liable_for_share_of_household_rent"] = {year: True}
            home.append(name)
        nation = c["country"]
        households[f"h{i}"] = dict(
            members=home,
            country={year: nation},
            region={year: "SOUTH_EAST" if nation == "ENGLAND" else nation},
            tenure_type={year: "RENT_PRIVATELY" if c["resident"] == "tenant" else "OWNED_OUTRIGHT"},
            council_tax={year: 3_000},
            savings={year: 0},
        )
    pid = {n: j for j, n in enumerate(people)}
    bid = {n: j for j, n in enumerate(benunits)}
    where_ = [([pid[f"p{i}_{k}"] for k in range(2)], bid[f"b{i}"]) for i in range(len(couples))]
    return dict(people=people, benunits=benunits, households=households), where_


def rule(c):
    """Rates due under SI 2012/2885 Sch 2 para 6 and WSI 2013/3029 Sch 2 para 6 and
    Sch 7 para 11, for a couple whose only facts are the ones drawn."""
    if "none" in c["benefit"] or c["resident"] in ("able", "tenant"):
        return 0
    if c["elder"] == 90 or c["elder"] == 55:
        return None
    carers = sum(x != "none" for x in c["carer"])
    if carers == 2:
        return 0
    if carers == 1 or "stopped" in c["benefit"]:
        return 1
    return 2


@pytest.mark.parametrize("year", [2015, 2023, 2026])
@pytest.mark.parametrize("mode", ["entered", "facts", "plain"])
def test_compare(year, mode):
    rng = np.random.default_rng([77, year, len(mode)])
    couples = [draw(rng, mode) for _ in range(N)]
    situation, places = build(couples, year)
    sims = {k: simulate(k, situation) for k in ("old", "new", "fixed")}
    get = {
        k: {v: np.asarray(s.calculate(v, year), dtype=float) for v in (NAME, "council_tax_reduction_pensioner")}
        for k, s in sims.items()
    }
    ctr = {k: np.asarray(s.calculate("council_tax_reduction", year), dtype=float) for k, s in sims.items()}
    s = sims["new"]
    liable = np.asarray(s.calculate(LIABLE, year), dtype=bool)
    pc_age = np.asarray(s.calculate("has_attained_state_pension_credit_qualifying_age", year), dtype=bool)
    rate = float(s.tax_benefit_system.parameters(f"{year}-04-30").gov.dwp.disability_premia.severe_single) * 52
    counts, examples, near = Counter(), {}, Counter()
    fired = same_wrong = 0
    income = np.asarray(s.calculate("council_tax_reduction_applicable_income", year), dtype=float)
    welsh = Counter()
    hospital = 0
    for i, (c, (ps, b)) in enumerate(zip(couples, places)):
        n = {k: get[k][NAME][b] / rate for k in get}
        total = {k: ctr[k][i] for k in ctr}
        hospital += "stopped" in c["benefit"] + c["carer"]
        kinds = ["P" if pc_age[p] else "W" for p in ps]
        L = "".join(sorted(x for x, p in zip(kinds, ps) if liable[p])) or "-"
        M = "".join(sorted(x for x, m in zip(kinds, c["named"]) if m)) or "-"
        fired += n["new"] > 0
        if abs(n["old"] - n["new"]) < 1e-3 and abs(total["old"] - total["new"]) < 0.01:
            continue
        law = rule(c)
        d_old, d_new, d_fix = (abs(n[k] - law) if law is not None else np.nan for k in ("old", "new", "fixed"))
        verdict = "nearer" if d_new < d_old - 1e-3 else "further" if d_new > d_old + 1e-3 else "even"
        up = total["new"] - total["old"]
        moved = "=" if abs(up) < 0.01 else "up" if up > 0 else "down"
        stop = ("B" if "stopped" in c["benefit"] else "") + ("C" if "stopped" in c["carer"] else "")
        key = (c["country"][:3], f"L={L}", f"N={M}", stop, f"{n['old']:.0f}>{n['new']:.0f}", f"fix{n['fixed']:.0f}", f"law{law}", moved, verdict + ("-elder" if c["elder"] else ""))
        counts[key] += 1
        near[verdict] += 1
        if year == 2026 and c["country"] == "WALES" and L == "W" and c["resident"] == "no" and not c["elder"] and law is not None and moved != "=":
            # WSI 2013/3029 Sch 7 paras 1(3), 9, 12 and 17 for the working-age applicant.
            w = kinds.index("W")
            amount = (159.85 + 64 + 31.40 * c["enhanced"][w] + 86.05 * law) * 52
            due = 3_000 - 0.2 * max(0, income[b] - amount)
            d = {k: abs(total[k] - max(due, 0)) for k in total}
            welsh[("B" if "stopped" in c["benefit"] else "C only", "total nearer" if d["new"] < d["old"] else "total further", "fix no worse" if d["fixed"] <= min(d["new"], d["old"]) + 0.01 else "fix worse")] += 1
            if "stopped" not in c["benefit"] and len(examples) < 2:
                examples[i] = (c["ages"], c["benefit"], c["carer"], c["pension"], {k: round(v, 2) for k, v in total.items()}, round(due, 2))
    lines = [f"RESULT {year} {mode}: {N} couples, {hospital} hospital, {fired} with a premium, {sum(counts.values())} differ {dict(near)}"]
    items = [f"{n_}x " + " ".join(k) for k, n_ in sorted(counts.items())]
    lines += ["R " + " | ".join(items[j : j + 5]) for j in range(0, len(items), 5)]
    lines += [f"WELSH {dict(welsh)}"] if welsh else []
    lines += [f"EX {x}" for x in examples.values()]
    pytest.fail("\n".join(lines), pytrace=False)
