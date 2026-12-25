"""Throwaway: whole households through the model, premium and reduction."""

import random

import pytest

from policyengine_uk import Simulation

STOP_CARER = "would_be_cared_for_by_carer_benefit_recipient_but_for_hospital_stay"
CARED = "is_cared_for_by_carer_benefit_recipient"
AA_STOP = "would_receive_aa_or_dla_care_but_for_hospital_stay"
PIP_STOP = "would_receive_pip_adp_padp_or_scottish_adult_dla_but_for_hospital_stay"
STATED = "carer_benefit_for_caring_for_this_person"
NEW = "council_tax_reduction_pensioner_severe_disability_premium"
OLD = "pension_age_severe_disability_premium"
AA = {"aa_category": "HIGHER"}
PIP = {"pip_dl_category": "STANDARD"}
ADP = {"adp_daily_living_category": "STANDARD"}
CA = {"receives_carers_allowance": True}
CSP = {"receives_carer_support_payment": True}
UC = {"has_uc_award_with_carer_element": True}
GONE = {STOP_CARER: True}
BLIND = {"is_blind": True}
YES, NO = {CARED: True}, {CARED: False}


def person(age, *facts):
    out = {"age": age, "has_uc_award_with_carer_element": False}
    if age >= 66:
        out["state_pension"] = 14000
    for fact in facts:
        out.update(fact)
    return out


def situation(homes, year, has_new):
    out = {"people": {}, "benunits": {}, "households": {}}
    for h, (nation, units) in enumerate(homes):
        members = []
        for u, unit in enumerate(units):
            names = []
            for facts in unit:
                name = f"p{h}_{len(members)}"
                facts = {k: v for k, v in facts.items() if has_new or k != STATED}
                out["people"][name] = {k: {year: v} for k, v in facts.items()}
                names.append(name)
                members.append(name)
            out["benunits"][f"u{h}_{u}"] = {"members": names, "would_claim_uc": {year: False}}
        out["households"][f"h{h:05d}"] = {
            "members": members, "country": {year: nation},
            "region": {year: {"ENGLAND": "NORTH_WEST"}.get(nation, nation)},
            "tenure_type": {year: "OWNED_OUTRIGHT"}, "council_tax": {year: 2000}, "savings": {year: 0},
        }
    return out


def run(homes, year, old=False):
    probe = Simulation(situation={"people": {"x": {"age": {year: 40}}}})
    has_new = NEW in probe.tax_benefit_system.variables
    sim = Simulation(situation=situation(homes, year, has_new))
    if old and has_new:
        variable = sim.tax_benefit_system.variables[NEW]
        for start in list(variable.formulas):
            variable.formulas[start] = lambda benunit, period, parameters: benunit(OLD, period)
    first, k = [], 0
    for _, units in homes:
        first.append(k)
        k += len(units)
    premium = sim.calculate(NEW if has_new else OLD, year)
    single = float(sim.tax_benefit_system.parameters(f"{year}-04-30").gov.dwp.disability_premia.severe_single) * 52
    couple = [int(round(float(sim.calculate("is_couple", year)[i]))) for i in first]
    return [float(premium[i]) for i in first], [float(x) for x in sim.calculate("council_tax_reduction", year)], couple, single, has_new


def home(nation, a, b, *others):
    return (nation, [[a, b], *others])


COUPLE = (person(75, AA, GONE), person(73, AA))
TWO = [person(45, PIP, CSP), person(43, PIP, UC)]
HOMES = {
    "N1 C on CSP, D on UC element": lambda n: home(n, *COUPLE, TWO),
    "N1r listed the other way": lambda n: home(n, COUPLE[1], COUPLE[0], TWO[::-1]),
    "N2 A's AA stopped, A blind": lambda n: home(n, person(75, {AA_STOP: True}, GONE, BLIND), person(73, AA), TWO),
    "N3 A on UC element, B on CSP, alone": lambda n: home(n, person(75, AA, GONE, UC), person(73, AA, CSP)),
    "N4 as N1, C on CA": lambda n: home(n, *COUPLE, [person(45, PIP, CA), person(43, PIP, UC)]),
    "N5 as N1, C no carer": lambda n: home(n, *COUPLE, [person(45, PIP), person(43, PIP, UC)]),
    "N6 as N1, D no carer": lambda n: home(n, *COUPLE, [person(45, PIP, CSP), person(43, PIP)]),
    "N7 as N1, inputs say nobody is cared for": lambda n: home(
        n, person(75, AA, GONE, NO), person(73, AA, NO), [person(45, PIP, CSP, NO), person(43, PIP, UC, NO)]),
    "N8 as N1, B named": lambda n: home(
        n, person(75, AA, GONE, NO), person(73, AA, YES), [person(45, PIP, CSP, NO), person(43, PIP, UC, NO)]),
    "S1 partner 60 on CDP and a stop": lambda n: home(n, person(75, AA), person(60, {"cdp_care_category": "HIGHER", PIP_STOP: True})),
    "S2 partner 18 on CDP and a stop": lambda n: home(n, person(75, AA), person(18, {"cdp_care_category": "HIGHER", PIP_STOP: True})),
    "L1 resident on ADP": lambda n: home(n, *COUPLE, [person(45, ADP)]),
    "L2 single C on CA": lambda n: home(n, *COUPLE, [person(45, PIP, CA)]),
    "L3 elder resident stated CSP, D on CA": lambda n: home(
        n, *COUPLE, [person(80, AA, {STATED: "CARER_SUPPORT_PAYMENT"})], [person(45, PIP, CA)]),
    "L4 two elder patients, on CA and UC": lambda n: home(n, *COUPLE, [person(82, AA, GONE, CA)], [person(80, AA, GONE, UC)]),
    "L4c two elder patients, on CA and CSP": lambda n: home(n, *COUPLE, [person(82, AA, GONE, CA)], [person(80, AA, GONE, CSP)]),
    "L5 both paid AA, A's carer stopped": lambda n: home(n, *COUPLE),
    "L6 B on ADP, B's AA stopped": lambda n: home(n, person(75, AA), person(73, ADP, {AA_STOP: True})),
    "L7 B named, C on UC, D on CA": lambda n: home(
        n, person(75, AA, GONE, NO), person(73, AA, YES), [person(45, PIP, UC, NO)], [person(43, PIP, CA, NO)]),
    "L7c B named, C on CSP, D on CA": lambda n: home(
        n, person(75, AA, GONE, NO), person(73, AA, YES), [person(45, PIP, CSP, NO)], [person(43, PIP, CA, NO)]),
}


@pytest.mark.parametrize("nation, years", [
    ("ENGLAND", [2015, 2016, 2017, 2022]), ("ENGLAND", [2023, 2024, 2025, 2026]),
    ("WALES", [2015, 2016, 2017, 2026]), ("SCOTLAND", [2015, 2016, 2017, 2026]),
])
def test_homes(nation, years):
    lines = []
    for year in years:
        homes = [f(nation) for f in HOMES.values()]
        p, r, couple, single, has_new = run(homes, year)
        lines.append(f"@@ {nation} {year} change={has_new} single={single:.2f} " + "; ".join(
            f"{name.split()[0]}{'' if c else '(not a couple)'} {x / single:.0f} {y:.2f}" for name, x, y, c in zip(HOMES, p, r, couple)))
    raise AssertionError("\n" + "\n".join(x[i : i + 380] for x in lines for i in range(0, len(x), 380)))


@pytest.mark.parametrize("nation, year", [
    ("ENGLAND", 2015), ("ENGLAND", 2017), ("SCOTLAND", 2015), ("WALES", 2016), ("WALES", 2026), ("ENGLAND", 2023), ("SCOTLAND", 2026), ("ENGLAND", 2026),
])
def test_random(nation, year):
    rng = random.Random(f"{nation}{year}")

    def one(age, named):
        facts = [rng.choice([AA if age >= 66 else PIP] * 5 + [ADP, {}, {}])]
        if rng.random() < 0.3:
            facts.append(BLIND)
        facts.append(rng.choice([{}, {}, CA, CSP, UC, {**CSP, **UC}]))
        if rng.random() < 0.4:
            facts.append(GONE)
        if rng.random() < 0.3:
            facts.append(rng.choice([{AA_STOP: True}, {PIP_STOP: True}]))
        if rng.random() < 0.3:
            facts.append({STATED: rng.choice(["CARERS_ALLOWANCE", "UNIVERSAL_CREDIT_CARER_ELEMENT", "CARER_SUPPORT_PAYMENT"])})
        if named:
            facts.append(rng.choice([YES, NO]))
        out = person(age, *facts)
        if out.get("state_pension"):
            out["state_pension"] = rng.choice([6000, 9000, 12000, 15000])
        return out

    for named in (False, True):
        homes = []
        for _ in range(1500):
            ages = [rng.randint(66, 90), rng.randint(66, 90)]
            others = [rng.choice([rng.randint(25, 60), rng.randint(66, 95)]) for _ in range(rng.randint(0, 2))]
            units = [[one(a, named) for a in ages]]
            if len(others) == 2 and rng.random() < 0.5:
                units.append([one(a, named) for a in others])
            else:
                units += [[one(a, named)] for a in others]
            homes.append((nation, units))
        new, old = run(homes, year), run(homes, year, old=True)
        up = down = lower = higher = odd = 0
        for a, b, x, y in zip(new[0], old[0], new[1], old[1]):
            down += a < b - 0.01
            up += a > b + 0.01
            lower += x < y - 0.01
            higher += x > y + 0.01
            odd += (x < y - 0.01 and not a < b - 0.01) or (x > y + 0.01 and not a > b + 0.01)
        line = f"@@ random {nation} {year} named={named}: homes {len(homes)}, premium less {down} more {up}, reduction less {lower} more {higher}, reduction moved the other way {odd}"
        globals().setdefault("LINES", []).append(line)
    raise AssertionError("\n" + "\n".join(LINES[-2:]))  # noqa: F821
