import json
import random
import traceback

import pytest

from policyengine_uk import Simulation

BASE = 1000
AGES = [0, 1, 5, 9, 10, 15, 16, 17, 18, 19, 20, 24, 30, 34, 35, 50, 66, 70]
REGIONS = ["LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND", "NORTH_EAST"]


def draw(rng):
    n = rng.randint(2, 4)
    names = rng.sample(["0", "1", "2", "7", "a", "b", "head", "True"], n)
    people = {}
    for name in names:
        facts = {}
        if rng.random() < 0.6:
            facts["age"] = {2026: rng.choice(AGES)}
        if rng.random() < 0.4:
            facts["employment_income"] = {2026: rng.choice([0, 3000, 5000, 20000])}
        if rng.random() < 0.1:
            facts["pip_dl"] = {2026: 5000}
        people[name] = facts
    out = {"people": people}
    for key in ("benunits", "households"):
        if rng.random() < 0.2:
            continue
        groups, rest = {}, list(names)
        rng.shuffle(rest)
        for g in range(rng.randint(1, 4)):
            take = [rest.pop() for _ in range(min(len(rest), rng.randint(0, 3)))]
            take = [int(t) if t.isdigit() and rng.random() < 0.4 else t for t in take]
            if len(take) == 1 and rng.random() < 0.4:
                take = take[0]
            group = {} if take == [] and rng.random() < 0.3 else {"members": take}
            groups[rng.choice([f"{key[0]}{g}", str(g)])] = group
        for group in groups.values():
            if key == "households":
                if rng.random() < 0.7:
                    group["rent"] = {2026: rng.choice([0, 6000, 12000, 30000])}
                if rng.random() < 0.6:
                    group["tenure_type"] = {
                        2026: rng.choice(["RENT_PRIVATELY", "RENT_FROM_COUNCIL"])
                    }
                if rng.random() < 0.5:
                    group["region"] = {2026: rng.choice(REGIONS)}
            elif rng.random() < 0.5:
                group["would_claim_uc"] = {2026: rng.random() < 0.5}
        out[key] = groups
    return out


@pytest.mark.parametrize("seed", range(BASE, BASE + 8))
def test_wide(seed):
    rng = random.Random(seed)
    found, other, fine = [], {}, 0
    for _ in range(110):
        situation = draw(rng)
        try:
            simulation = Simulation(situation=situation)
        except Exception as error:
            other[type(error).__name__] = other.get(type(error).__name__, 0) + 1
            continue
        try:
            simulation.calculate("household_net_income", 2026)
            fine += 1
        except Exception as error:
            text = traceback.format_exc()
            found.append((len(json.dumps(situation)), situation, repr(error)[:200], text))
    print("COUNT", seed, "fine", fine, "refused when built", other, "stops", len(found))
    seen = set()
    for _, situation, error, text in sorted(found, key=lambda f: f[0]):
        if error in seen:
            continue
        seen.add(error)
        print("STOPS", error, json.dumps(situation))
        print("TRACE", text[-3000:])
    assert False, ("COUNT", seed, fine, other, [(f[2], json.dumps(f[1])) for f in found][:4])
