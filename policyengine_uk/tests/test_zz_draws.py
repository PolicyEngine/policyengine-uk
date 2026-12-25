import warnings
from itertools import permutations

import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.tests.zz_old.old_premium import old_ctr_premium

N = 800
NAME = "council_tax_reduction_pensioner_severe_disability_premium"
START = {"ENGLAND": 2016, "SCOTLAND": 2016, "WALES": 2017, "NORTHERN_IRELAND": 0}
UC = "UNIVERSAL_CREDIT_CARER_ELEMENT"
STATED = "carer_benefit_for_caring_for_this_person"
UCA = "has_uc_award_with_carer_element"
CSTOP = "would_be_cared_for_by_carer_benefit_recipient_but_for_hospital_stay"


class Tally(UserWarning):
    pass


def draw(rng, y, supplied):
    nation = str(rng.choice(["ENGLAND", "SCOTLAND", "WALES", "WALES", "NORTHERN_IRELAND"], p=[0.3, 0.3, 0.2, 0.15, 0.05]))
    units = [2] + ([1] * int(rng.choice([0, 1, 2, 3])) if rng.random() < 0.8 else [2] + [1] * int(rng.choice([0, 1])))
    people = []
    for u, size in enumerate(units):
        for _ in range(size):
            old = u == 0 or (size == 2 and rng.random() < 0.7)
            p = {
                "age": int(rng.choice([70, 78, 80])) if old else int(rng.choice([30, 40, 40, 81])),
                "is_blind": bool(rng.random() < 0.07),
                "would_receive_aa_or_dla_care_but_for_hospital_stay": bool(u == 0 and rng.random() < 0.25),
                "would_receive_pip_adp_padp_or_scottish_adult_dla_but_for_hospital_stay": bool(u == 0 and rng.random() < 0.15),
                CSTOP: bool(old and rng.random() < 0.3),
                "receives_carers_allowance": bool(rng.random() < 0.25),
                "receives_carer_support_payment": bool(rng.random() < 0.25 and y >= 2022),
                UCA: bool(rng.random() < 0.25),
                "aa_category": "NONE",
                "pip_dl_category": "NONE",
                "is_claimant_or_partner": True,
            }
            k = str(rng.choice(["none", "aa", "pip"], p=[0.12, 0.44, 0.44]))
            if k == "aa":
                p["aa_category"] = "HIGHER"
            if k == "pip":
                p["pip_dl_category"] = "STANDARD"
            if rng.random() < 0.4:
                p[STATED] = str(rng.choice(["CARERS_ALLOWANCE", UC] + ["CARER_SUPPORT_PAYMENT"] * (y >= 2022)))
            if supplied:
                p["is_cared_for_by_carer_benefit_recipient"] = bool(rng.random() < 0.55)
            people.append(p)
    return nation, units, people


def run(homes, y, reverse=False):
    """homes: (nation, units, people, letters). The first unit's three amounts."""
    s = {"people": {}, "benunits": {}, "households": {}}
    for h, (nation, units, people, letters) in enumerate(homes):
        names = [f"{letters[i]}{h}" for i in range(len(people))]
        groups, at = [], 0
        for size in units:
            groups.append(names[at : at + size])
            at += size
        entry = list(zip(names, people))
        for name, p in entry[::-1] if reverse else entry:
            s["people"][name] = {a: {y: b} for a, b in p.items()}
        for u, members in reversed(list(enumerate(groups))) if reverse else enumerate(groups):
            s["benunits"][f"b{h}_{u}"] = {"members": members[::-1] if reverse else members}
        s["households"][f"h{h}"] = {
            "members": names,
            "country": {y: nation},
            "region": {y: "SOUTH_EAST" if nation == "ENGLAND" else nation},
        }
    sim = Simulation(situation=s)
    if "old_ctr_premium" not in sim.tax_benefit_system.variables:
        sim.tax_benefit_system.add_variable(old_ctr_premium)
    out = []
    for v in (NAME, "old_ctr_premium", "pension_age_severe_disability_premium"):
        a = dict(zip(s["benunits"], np.asarray(sim.calculate(v, y))))
        out.append([a[f"b{h}_0"] for h in range(len(homes))])
    return out


@pytest.mark.parametrize("supplied", [False, True])
@pytest.mark.parametrize("year", range(2015, 2027))
def test_draws(year, supplied):
    y = year
    rng = np.random.default_rng(1000 + year * 2 + supplied)
    homes = []
    for _ in range(N):
        nation, units, people = draw(rng, y, supplied)
        homes.append((nation, units, people, list(rng.permutation(list("abcdefgh")))))
    new, before, main = run(homes, y)
    renamed = [(n, u, p, list(rng.permutation(list("abcdefgh")))) for n, u, p, _ in homes]
    again, old_again, _ = run(renamed, y, reverse=True)
    moved = [h for h in range(N) if new[h] != again[h]]
    unexplained = []
    for h in moved:
        _, units, people, _ = homes[h]
        same_age = units[:2] == [2, 2] and max(x["age"] for x in people[:2]) == max(x["age"] for x in people[2:4])
        if supplied or not same_age or (y >= 2017 and before[h] == old_again[h]):
            unexplained.append((homes[h][:3], new[h], again[h], before[h], old_again[h]))
    # Before the element is listed, the pushed formula in England, where Carer
    # Support Payment isn't listed, with that payment in the element's place.
    stripped = []
    for n, u, p, l in homes:
        q = []
        for x in p:
            x = {**x, UCA: False, "receives_carer_support_payment": x["receives_carer_support_payment"] or (x[UCA] and not x["receives_carers_allowance"])}
            if x.get(STATED) == UC:
                x[STATED] = "CARER_SUPPORT_PAYMENT"
            q.append(x)
        stripped.append(("ENGLAND" if n == "SCOTLAND" else n, u, q, l))
    _, bare, bare_main = run(stripped, y)
    dates = names = stated_unlisted = 0
    bad = []
    lower = []
    for h in range(N):
        nation, units, people, _ = homes[h]
        if y < START[nation]:
            dates += new[h] != before[h]
            if new[h] < before[h] or new[h] != bare[h] or main[h] != bare_main[h]:
                bad.append(("date", y, homes[h], new[h], before[h], main[h], bare[h]))
            continue
        if new[h] == before[h]:
            continue
        n = len(people)
        perms = list(permutations("abcdef"[:n]))
        perms = perms if len(perms) <= 120 else [perms[i] for i in rng.choice(len(perms), 240, replace=False)]
        _, olds, _ = run([(nation, units, people, p) for p in perms], y)
        if len(set(olds)) > 1 and new[h] in set(olds):
            names += 1
            if new[h] < max(olds):
                facts = [{k: v for k, v in x.items() if v not in (False, "NONE") and k != "is_claimant_or_partner"} for x in people]
                warnings.warn(f"LOWER {y} {nation} {units} new {new[h]} main {main[h]} pushed {sorted(set(map(float, olds)))} {facts}", Tally)
        else:
            bad.append(("name", y, homes[h], new[h], before[h], main[h], set(olds)))
    less = sum(a < b for a, b in zip(new, main))
    warnings.warn(f"DRAWS {year} {supplied}: dates {dates}, names {names}, stated {stated_unlisted}, moved {len(moved)}, bad {len(bad)}, below main {less}, above main {sum(a > b for a, b in zip(new, main))}, pushed below main {sum(a < b for a, b in zip(before, main))}", Tally)
    assert not bad, str([[({k: v for k, v in x.items() if v not in (False, 'NONE')} if isinstance(x, dict) else x) for x in b[2][2]] + list(b[3:]) + [b[2][0]] for b in bad[:3]])[:3500]
    assert not unexplained, str(unexplained[:2])[:3000]
    if year == 2015:
        assert dates > 0
    if year >= 2017:
        assert dates == 0
