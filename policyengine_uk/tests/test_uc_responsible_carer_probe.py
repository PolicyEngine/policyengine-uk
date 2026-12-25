"""Prints Universal Credit results for made-up families, and fails on purpose."""

import base64
import json
import random
import zlib

import pytest

YEARS = [2015, 2016, 2017, 2018, 2020, 2022, 2024, 2025, 2026, 2027, 2028, 2029]
REGIONS = ["NORTH_WEST", "LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]
FLAGS = [
    "uc_is_adopter_in_first_year",
    "uc_is_foster_parent_or_new_friend_or_family_carer",
    "uc_is_responsible_foster_parent_of_child_under_one",
    "uc_is_in_startup_period",
    "uc_limited_capability_for_WRA",
    "uc_limited_capability_for_work",
    "is_carer_for_benefits",
    "uc_is_in_pregnancy_or_post_confinement_period",
    "uc_is_student_with_no_work_related_requirements",
    "uc_is_ineligible_partner",
]


def families(year, count=60):
    """Families of one or two adults, each a list of people and a home."""
    draw = random.Random(3381 * year)
    result = []
    for _ in range(count):
        age = draw.choice([22, 28, 35, 35, 44, 58])
        first = {
            "age": age,
            "hours_worked": draw.choice([0, 0, 1_820, 1_040]),
            "self_employment_income": draw.choice([0, 1, 2_000, 6_000, 12_000, -3_000]),
            "employment_income_before_lsr": draw.choice([0, 0, 5_000, 9_000]),
        }
        second = dict(first)
        if draw.random() < 0.6:
            second["self_employment_income"] = draw.choice([0, 1, 4_000, 9_000, -5_000])
        if draw.random() < 0.4:
            second["employment_income_before_lsr"] = draw.choice([0, 7_000, 15_000])
        if draw.random() < 0.12:
            second["hours_worked"] = draw.choice([0, 520, 1_950])
        if draw.random() < 0.12:
            second["age"] = age + draw.choice([-3, 4])
        if draw.random() < 0.6:
            draw.choice([first, second])[draw.choice(FLAGS)] = True
        adults = [first, second]
        if draw.random() < 0.08:
            adults = [first]
            first.pop("uc_is_ineligible_partner", None)
        ages = draw.choice([[0], [1], [2], [3], [4], [7], [10], [14], [1, 6], [4, 9]])
        if draw.random() < 0.06:
            ages = []
        home = {
            "region": draw.choice(REGIONS),
            "rent": draw.choice([0, 6_000]),
            "tenure_type": "RENT_PRIVATELY",
        }
        result.append((adults, ages, home))
    return result


def results(year, listed, nominated=None):
    """[award, net income, nominee] for each family, adults listed in turn."""
    import numpy as np

    from policyengine_uk import Simulation

    situation = {"people": {}, "benunits": {}, "households": {}}
    for i, (adults, ages, home) in enumerate(families(year)):
        order = listed if len(adults) == 2 else [0]
        names = []
        for j in order:
            facts = {**adults[j], "is_claimant_or_partner": True, "is_parent": True}
            if nominated is not None:
                facts["uc_is_responsible_carer"] = bool(ages) and (
                    j == nominated or len(adults) == 1
                )
            names.append(f"adult {i} {j}")
            situation["people"][names[-1]] = {k: {year: v} for k, v in facts.items()}
        for j, age in enumerate(ages):
            names.append(f"child {i} {j}")
            facts = {"age": age, "is_claimant_or_partner": False}
            situation["people"][names[-1]] = {k: {year: v} for k, v in facts.items()}
        situation["benunits"][f"family {i}"] = {"members": names}
        situation["households"][f"home {i}"] = {
            "members": names,
            **{k: {year: v} for k, v in home.items()},
        }
    simulation = Simulation(situation=situation)
    award = np.asarray(simulation.calculate("universal_credit", year))
    net = np.asarray(simulation.calculate("household_net_income", year))
    chosen = np.asarray(simulation.calculate("uc_is_responsible_carer", year))
    who = [[] for _ in award]
    for name, flag in zip(situation["people"], chosen.tolist()):
        if flag:
            who[int(name.split()[1])].append(int(name.split()[2]))
    return [
        [round(float(a), 2), round(float(n), 2), w] for a, n, w in zip(award, net, who)
    ]


@pytest.mark.parametrize("part", range(4))
def test_print(part):
    table = {}
    for year in YEARS[part::4]:
        base = results(year, [0, 1])
        turned = results(year, [1, 0])
        table[year] = [
            base,
            [0 if a == b else b for a, b in zip(base, turned)],
            *(
                [0 if a[:2] == b[:2] else b[0] for a, b in zip(base, chosen)]
                for chosen in (results(year, [0, 1], 0), results(year, [0, 1], 1))
            ),
        ]
    packed = zlib.compress(json.dumps(table, separators=(",", ":")).encode(), 9)
    text = base64.b64encode(packed).decode()
    for i in range(0, len(text), 380):
        print(f"ROW{part}:{i // 380:03d}:{text[i : i + 380]}")
    pytest.fail("printed on purpose", pytrace=False)
