import random
import traceback

from policyengine_uk import Simulation


def draw(rng):
    n = rng.randint(2, 4)
    names = rng.sample(["0", "1", "2", "a", "b"], n)
    people = {}
    for name in names:
        facts = {}
        if rng.random() < 0.8:
            facts["age"] = {2026: rng.choice([0, 5, 9, 15, 17, 20, 30, 34, 50, 70])}
        if rng.random() < 0.5:
            facts["employment_income"] = {2026: rng.choice([0, 5000, 20000, 60000])}
        people[name] = facts
    out = {"people": people}
    for key in ("benunits", "households"):
        if rng.random() < 0.15:
            continue
        groups, rest = {}, list(names)
        rng.shuffle(rest)
        for g in range(rng.randint(1, 3)):
            take = [rest.pop() for _ in range(min(len(rest), rng.randint(0, 3)))]
            groups[f"{key[0]}{g}"] = {"members": take}
        for group in groups.values():
            if key == "households" and rng.random() < 0.7:
                group["rent"] = {2026: rng.choice([0, 6000, 12000])}
                group["tenure_type"] = {
                    2026: rng.choice(["RENT_PRIVATELY", "RENT_FROM_COUNCIL"])
                }
            if key == "benunits" and rng.random() < 0.5:
                group["would_claim_uc"] = {2026: rng.random() < 0.5}
        out[key] = groups
    return out


def stops(situation):
    try:
        Simulation(situation=situation).calculate("household_net_income", 2026)
    except Exception as error:
        return f"{type(error).__name__}: {error}"[:300]
    return None


def test_find_the_smallest_stop():
    rng = random.Random(5407)
    found = {}
    for _ in range(260):
        situation = draw(rng)
        error = stops(situation)
        if error is None:
            continue
        size = len(str(situation))
        if error not in found or size < found[error][0]:
            found[error] = (size, situation)
    for error, (_, situation) in found.items():
        print("STOPS", error, situation)
        try:
            simulation = Simulation(situation=situation)
            for name in (
                "LHA_allowed_bedrooms",
                "LHA_additional_bedrooms",
                "housing_benefit_LHA_allowed_bedrooms",
            ):
                print(name, simulation.calculate(name, 2026).tolist())
            simulation.calculate("household_net_income", 2026)
        except Exception:
            print(traceback.format_exc()[-2500:])
    assert not found, list(found)
