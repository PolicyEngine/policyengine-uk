"""No Child Benefit for a foster child.

SSCBA 1992 Sch 9 para 1(c) and SI 2006/223 reg 18: no one is entitled to Child
Benefit for a child in accommodation a local authority provides at public cost.
Reg 16(3) denies the foster carer the exceptions in reg 16(1). Weekly rates,
eldest and other children, are SI 2006/965 reg 2(1) in each year; the model
pays 52 weeks.
"""

import numpy as np
import pytest

from policyengine_uk import Simulation

ELDEST_AND_OTHER = {
    2015: (20.70, 13.70),
    2016: (20.70, 13.70),
    2017: (20.70, 13.70),
    2018: (20.70, 13.70),
    2019: (20.70, 13.70),
    2020: (21.05, 13.95),
    2021: (21.15, 14.00),
    2022: (21.80, 14.45),
    2023: (24.00, 15.90),
    2024: (25.60, 16.95),
    2025: (26.05, 17.25),
    2026: (27.05, 17.90),
}


def simulate(year, families, variables, reform=None):
    """One simulation of many households: each is (region, benefit units), and
    a benefit unit is a list of people's inputs. Returns each variable's
    values, and (household, benefit unit, person) for each person."""
    people, benunits, households, index = {}, {}, {}, []
    for h, (region, units) in enumerate(families):
        members = []
        for b, unit in enumerate(units):
            names = [f"p{h}_{b}_{i}" for i in range(len(unit))]
            for i, (name, inputs) in enumerate(zip(names, unit)):
                people[name] = {k: {year: v} for k, v in inputs.items()}
                index.append((h, b, i))
            benunits[f"b{h}_{b}"] = {"members": names}
            members += names
        households[f"h{h}"] = {"members": members, "region": {year: region}}
    situation = {"people": people, "benunits": benunits, "households": households}
    sim = Simulation(situation=situation, reform=reform)
    return {v: np.asarray(sim.calculate(v, year)) for v in variables}, index


NATIONS = ("LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND")
CARER = dict(age=40, employment_income=30_000, is_parent=True)
FOSTER = dict(is_looked_after_by_local_authority=True)


def test_a_foster_child_brings_no_child_benefit():
    """2026-27: the carer's own child of 5 brings £27.05 x 52 = £1,406.60. The
    model used to add the foster child of 10, for £2,337.40."""
    result, _ = simulate(
        2026,
        [
            ("LONDON", [[CARER, dict(age=5), dict(age=10, **FOSTER)]]),
            ("LONDON", [[CARER, dict(age=10, **FOSTER)]]),
        ],
        ["child_benefit"],
    )
    assert result["child_benefit"] == pytest.approx([1_406.60, 0], abs=0.01)


@pytest.mark.parametrize("year", ELDEST_AND_OTHER)
def test_random_families_match_the_schedule(year):
    """Every year and nation, one or two adults and sometimes a second family:
    the eldest own child brings the higher rate, others the lower, and foster
    children under 18 nothing."""
    rng = np.random.default_rng(year)
    eldest, other = ELDEST_AND_OTHER[year]
    families, expected = [], []
    for h in range(80):
        units = []
        for _ in range(1 + h % 2):
            unit = [dict(CARER, is_claimant_or_partner=True)]
            if rng.random() < 0.5:
                unit.append(dict(age=38, is_parent=True, is_claimant_or_partner=True))
            paid = 0
            for _ in range(rng.integers(0, 5)):
                # 18 and over are no longer looked after, whatever the flag.
                age, foster = int(rng.integers(0, 20)), bool(rng.random() < 0.4)
                unit.append(
                    dict(
                        age=age,
                        is_looked_after_by_local_authority=foster,
                        is_claimant_or_partner=False,
                        current_education=(
                            "UPPER_SECONDARY" if age > 15 else "PRIMARY"
                        ),
                        age_started_or_accepted_current_education_or_training=16,
                    )
                )
                paid += not (foster and age < 18)
            units.append(unit)
            expected.append(52 * (eldest + other * (paid - 1)) if paid else 0)
        families.append((NATIONS[h % 4], units))
    result, _ = simulate(year, families, ["child_benefit"])
    assert result["child_benefit"] == pytest.approx(expected, abs=0.02)


def test_the_charge_follows_the_smaller_payment():
    """At £70,000 in 2026-27 the charge is 50% of £1,406, £703."""
    result, _ = simulate(
        2026,
        [
            (
                "WALES",
                [
                    [
                        dict(CARER, employment_income=70_000),
                        dict(age=5),
                        dict(age=10, **FOSTER),
                    ]
                ],
            )
        ],
        ["CB_HITC"],
    )
    assert result["CB_HITC"].sum() == 703


def test_a_child_placed_for_adoption_still_counts():
    """Reg 16(4) excludes them only while the authority pays for their keep
    under a power it lists. Left out, the model assumes that it doesn't."""
    result, _ = simulate(
        2026,
        [("SCOTLAND", [[CARER, dict(age=3, is_placed_for_adoption=True)]])],
        ["child_benefit"],
    )
    assert result["child_benefit"] == pytest.approx([1_406.60], abs=0.01)


def test_a_reform_to_the_rate_leaves_foster_children_out():
    """At £50 a week for the eldest: £50 x 52 = £2,600, and no more."""
    result, _ = simulate(
        2026,
        [("LONDON", [[CARER, dict(age=5), dict(age=10, **FOSTER)]])],
        ["child_benefit"],
        reform={"gov.hmrc.child_benefit.amount.eldest": {"2026": 50}},
    )
    assert result["child_benefit"] == pytest.approx([2_600], abs=0.01)


def test_a_foster_child_is_still_placed_with_the_family_for_other_benefits():
    result, _ = simulate(
        2026,
        [("LONDON", [[CARER, dict(age=10, **FOSTER)]])],
        ["is_child_or_young_person_placed_with_family"],
    )
    assert result["is_child_or_young_person_placed_with_family"].tolist() == [0, 1]
