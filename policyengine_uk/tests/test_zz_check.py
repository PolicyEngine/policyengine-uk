"""Throwaway: hand-worked households for Healthy Start."""

import numpy as np
import pytest

from policyengine_uk import Scenario, Simulation

Y = 2026
LA = {"is_looked_after_by_local_authority": True}
IN = {"healthy_start_mother_location": "IN_BENEFIT_UNIT"}
OUT = {"healthy_start_mother_location": "ELSEWHERE"}


def make(families, year=Y):
    s = {"people": {}, "benunits": {}, "households": {}}
    for i, (region, unit, people) in enumerate(families):
        names = []
        for j, p in enumerate(people):
            n = f"p{i}_{j}"
            names.append(n)
            s["people"][n] = {
                k: (v if isinstance(v, dict) else {year: v}) for k, v in p.items()
            }
        s["benunits"][f"b{i}"] = {
            "members": names,
            **{k: (v if isinstance(v, dict) else {year: v}) for k, v in unit.items()},
        }
        s["households"][f"h{i}"] = {"members": names, "region": {year: region}}
    return s


def run(families, year=Y, **kw):
    sim = Simulation(situation=make(families, year), **kw)
    got = np.asarray(sim.calculate("healthy_start_vouchers", year))
    return sim, [round(float(x), 2) for x in got]


UC = {"universal_credit": 1_000}
A = {"age": 30}
B = {"age": 0, "date_of_birth": 20260406}
G = {"age": 45, "is_parent": True, "is_claimant_or_partner": True}
S = {"is_parent": True, "current_education": "UPPER_SECONDARY"}

CASES = {
    "report P2a": (("LONDON", UC, [A, B | LA | IN]), [0, 241.80]),
    "nothing entered": (("LONDON", UC, [A, B | LA]), [0, 0]),
    "lives with parent, flag off": (("LONDON", UC, [A, B]), [0, 483.60]),
    "report turns 16": (
        (
            "LONDON",
            UC,
            [G, S | {"age": 16, "date_of_birth": 20100706}, B | LA | IN],
        ),
        [0, 0, 181.35],
    ),
    "earnings on limit": (
        (
            "WALES",
            UC | {"uc_earned_income_before_work_allowance": 4_896},
            [A, B | LA | IN],
        ),
        [0, 241.80],
    ),
    "earnings over limit": (
        (
            "WALES",
            UC | {"uc_earned_income_before_work_allowance": 4_897},
            [A, B | LA | IN],
        ),
        [0, 0],
    ),
    "no award": (("LONDON", {"universal_credit": 0}, [A, B | LA | IN]), [0, 0]),
    "scotland": (("SCOTLAND", UC, [A, B | IN]), [0, 0]),
    "born mid year": (
        ("NORTHERN_IRELAND", UC, [A, B | LA | IN | {"date_of_birth": 20260706}]),
        [0, 181.35],
    ),
    "turned one on 6 April": (
        ("LONDON", UC, [A, {"age": 1, "date_of_birth": 20250406} | LA | IN]),
        [0, 0],
    ),
    "older child, input entered": (("LONDON", UC, [A, {"age": 3} | IN]), [0, 241.80]),
    "four": (("LONDON", UC, [A, {"age": 4} | IN]), [0, 0]),
    "no roles entered, daughter 17 flagged": (
        (
            "LONDON",
            UC,
            [{"age": 45, "is_parent": True}, S | {"age": 17}, B],
        ),
        [0, 0, 483.60],
    ),
    "no roles entered, daughter 15 flagged": (
        (
            "LONDON",
            UC,
            [{"age": 45, "is_parent": True}, S | {"age": 15}, B],
        ),
        [0, 0, 241.80],
    ),
    "no roles or flags": (
        (
            "LONDON",
            UC,
            [{"age": 45}, {"age": 17, "current_education": "UPPER_SECONDARY"}, B],
        ),
        [0, 0, 483.60],
    ),
    "couple": (("LONDON", UC, [A, {"age": 32}, B]), [0, 0, 483.60]),
    "negative weeks": (
        ("LONDON", UC, [A | {"healthy_start_pregnancy_paid_weeks": -5}, B]),
        [0, 483.60],
    ),
    "lone father": (("LONDON", UC, [A, B | OUT]), [0, 241.80]),
    "pregnant mother of a looked-after baby": (
        ("LONDON", UC, [A | {"healthy_start_pregnancy_paid_weeks": 20}, B | LA | IN]),
        [93.0, 241.80],
    ),
    "mother herself looked after": (
        ("LONDON", UC, [G, S | {"age": 16} | LA, B | IN]),
        [0, 0, 241.80],
    ),
}


@pytest.mark.parametrize("name", CASES)
def test_alone(name):
    family, expected = CASES[name]
    assert run([family])[1] == pytest.approx(expected, abs=0.02)


def without_roles(family):
    region, unit, people = family
    drop = "is_claimant_or_partner"
    return region, unit, [{k: v for k, v in p.items() if k != drop} for p in people]


@pytest.mark.parametrize("roles", [False])
def test_all_together_and_reversed(roles):
    names = [n for n in CASES if roles or n != "mother herself looked after"]
    for order in (names, names[::-1]):
        want = sum((CASES[n][1] for n in order), [])
        got = run([CASES[n][0] if roles else without_roles(CASES[n][0]) for n in order])[1]
        assert got == pytest.approx(want, abs=0.02)


def test_five_families_with_a_claim_flag():
    child = {"age": 1, "date_of_birth": 20250406}
    preg = A | {"healthy_start_pregnancy_paid_weeks": 20}
    got = run(
        [
            ("LONDON", UC, [A, child]),
            ("LONDON", UC, [preg, child]),
            ("LONDON", UC | {"would_claim_healthy_start": False}, [A, child]),
            ("LONDON", UC | {"would_claim_healthy_start": True}, [A, child]),
            ("LONDON", UC | {"would_claim_healthy_start": True}, [preg, child]),
        ]
    )[1]
    assert got == pytest.approx([0, 0, 0, 0, 0, 0, 0, 241.80, 93, 241.80], abs=0.02)


def test_income_support_2024():
    unit = {"universal_credit": 0, "income_support": 4_000}
    baby = {"age": 0, "date_of_birth": 20240406}
    sim, got = run(
        [("LONDON", unit, [A, baby | LA | IN]), ("LONDON", unit, [A, baby])], 2024
    )
    assert got == pytest.approx([0, 221, 0, 442], abs=0.02)


def test_daughters_own_income_support_without_working_tax_credit():
    unit = {"universal_credit": 0, "child_tax_credit": 0, "working_tax_credit": 0}
    daughter = {
        "age": 22,
        "is_claimant_or_partner": False,
        "is_parent": True,
        "current_education": "NOT_IN_EDUCATION",
        "income_support_reported": 5_000,
    }
    people = [{"age": 50, "is_claimant_or_partner": True}, daughter]
    baby = {"age": 0, "date_of_birth": 20240406}
    assert run([("LONDON", unit, people + [baby | IN])], 2024)[1] == pytest.approx(
        [0, 0, 221], abs=0.02
    )
    assert run([("LONDON", unit, people + [baby])], 2024)[1] == pytest.approx(
        [0, 0, 0], abs=0.02
    )


def test_the_entry_carries_to_later_years():
    baby = {
        "age": {2025: 0, 2026: 1},
        "date_of_birth": {2025: 20250706, 2026: 20250706},
        "is_looked_after_by_local_authority": {2025: True},
        "healthy_start_mother_location": {2025: "IN_BENEFIT_UNIT"},
    }
    fam = (
        "LONDON",
        {"universal_credit": {2025: 1_000, 2026: 1_000}},
        [{"age": {2025: 30, 2026: 31}}, baby],
    )
    sim = Simulation(situation=make([fam], 2025))
    assert sim.calculate("healthy_start_vouchers", 2025)[1] == pytest.approx(
        39 * 4.25, abs=0.02
    )
    assert sim.calculate("healthy_start_vouchers", 2026)[1] == pytest.approx(
        13 * 4.65, abs=0.02
    )


@pytest.mark.parametrize(
    "path, value, expected",
    [
        ("gov.dhsc.healthy_start.basic_rate", 10, [0, 520]),
        ("gov.dhsc.healthy_start.higher_rate_multiplier", 3, [0, 483.60]),
        ("gov.dhsc.healthy_start.higher_rate_multiplier", 1, [0, 0]),
        ("gov.dhsc.healthy_start.mother_age_limit", 31, [0, 0]),
    ],
)
def test_reforms(path, value, expected):
    scenario = Scenario(parameter_changes={path: {"2026": value}})
    assert run([CASES["report P2a"][0]], scenario=scenario)[1] == pytest.approx(
        expected, abs=0.02
    )


def test_spending_and_income_count_it_once():
    family = CASES["report P2a"][0]
    a = Simulation(situation=make([family]))
    b = Simulation(
        situation=make(
            [(family[0], family[1] | {"would_claim_healthy_start": False}, family[2])]
        )
    )
    for v in ("household_benefits", "gov_spending", "hbai_benefits"):
        d = float(a.calculate(v, Y)[0] - b.calculate(v, Y)[0])
        assert d == pytest.approx(241.80, abs=0.05), v


@pytest.mark.parametrize("flag, newborn", [(True, 241.80), (False, 483.60)])
def test_a_claimants_newborn_beside_a_daughter_of_15(flag, newborn):
    family = (
        "LONDON",
        UC,
        [
            G,
            {"age": 15, "is_parent": flag, "current_education": "LOWER_SECONDARY"},
            B,
            {"age": 1, "date_of_birth": 20250406},
        ],
    )
    assert run([family])[1] == pytest.approx([0, 0, newborn, 241.80], abs=0.02)


def test_a_dataset_can_hold_the_mothers_location():
    import pandas as pd

    from policyengine_uk.data import UKMultiYearDataset, UKSingleYearDataset
    from policyengine_uk.data.economic_assumptions import extend_single_year_dataset
    from policyengine_uk.system import system

    single = UKSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": [1, 2, 3, 4],
                "person_benunit_id": [1, 1, 2, 2],
                "person_household_id": [1, 1, 2, 2],
                "age": [30, 0, 30, 0],
                "months_since_last_birthday": [6.0] * 4,
                "employment_income": [0.0] * 4,
                "is_looked_after_by_local_authority": [False, True, False, True],
                "healthy_start_mother_location": [
                    "UNKNOWN",
                    "IN_BENEFIT_UNIT",
                    "UNKNOWN",
                    "UNKNOWN",
                ],
            }
        ),
        benunit=pd.DataFrame(
            {
                "benunit_id": [1, 2],
                "universal_credit": [5_000.0] * 2,
                "would_claim_healthy_start": [True] * 2,
            }
        ),
        household=pd.DataFrame(
            {
                "household_id": [1, 2],
                "household_weight": [1.0] * 2,
                "region": ["LONDON"] * 2,
                "tenure_type": ["OWNED_OUTRIGHT"] * 2,
                "rent": [0.0] * 2,
                "council_tax": [0.0] * 2,
            }
        ),
        fiscal_year=2025,
    )
    sim = Simulation(dataset=UKMultiYearDataset(datasets=[single]))
    got = np.asarray(sim.calculate("healthy_start_vouchers", 2025))
    assert got == pytest.approx([0, 221, 0, 0], abs=0.02)
    longer = extend_single_year_dataset(single, system.parameters, end_year=2026)
    got = np.asarray(Simulation(dataset=longer).calculate("healthy_start_vouchers", 2026))
    assert got == pytest.approx([0, 241.80, 0, 0], abs=0.02)
