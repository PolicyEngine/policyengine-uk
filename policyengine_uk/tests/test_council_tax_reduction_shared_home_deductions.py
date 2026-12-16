"""Shared bills and non-dependant deductions under the 2026 council schemes."""

from bisect import bisect_right

import pytest
from hypothesis import example, given, settings, strategies as st

from policyengine_uk import Simulation

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")

YEAR = 2026
EVERYONE = "EVERY_JOINT_OCCUPIER"
HEAD = "HOUSEHOLD_HEAD_FAMILY"
OTHERS = "OTHER_JOINT_OCCUPIERS"

# Merton para 30(1)-(2), Oxford para 43, SSI 2021/249 reg 90 (SSI 2026/56)
# and WSI 2013/3029 Sch 6 para 5 (WSI 2026/13). Bands include the lower bound.
SCALES = {
    "MERTON": ("ENGLAND", [279, 485, 605], [5.20, 10.60, 13.30, 15.95]),
    "OXFORD": ("ENGLAND", [279, 485, 605], [5.20, 10.60, 13.30, 15.95]),
    "CITY_OF_EDINBURGH": ("SCOTLAND", [286, 497, 614], [5.55, 10.95, 13.90, 16.55]),
    "CARDIFF": ("WALES", [279, 485, 605], [6.70, 13.35, 16.80, 20.05]),
}


@settings(max_examples=10, derandomize=True, deadline=None)
@given(
    council=st.sampled_from(list(SCALES)),
    arrangement=st.sampled_from(
        ["two owners", "three owners", "married", "unmarried", "student"]
    ),
    bill=st.integers(300, 4_000),
    weekly_pay=st.integers(0, 800),
    lodger=st.booleans(),
    residence=st.sampled_from([EVERYONE, HEAD, OTHERS]),
)
@example("MERTON", "student", 1_800, 577, False, OTHERS)
@example("MERTON", "two owners", 1_800, 577, True, EVERYONE)
@example("OXFORD", "married", 1_800, 0, False, EVERYONE)
@example("OXFORD", "unmarried", 1_800, 0, False, EVERYONE)
@example("CITY_OF_EDINBURGH", "three owners", 1_800, 497, False, OTHERS)
@example("CARDIFF", "two owners", 1_800, 279, False, HEAD)
def test_shared_home_deductions(
    council, arrangement, bill, weekly_pay, lodger, residence
):
    country, thresholds, rates = SCALES[council]
    couple = arrangement in ("married", "unmarried")
    owners = 2 if arrangement in ("two owners", "student") else 3
    people = {}
    families = {}
    for i in range(owners):
        name = f"resident_{i}"
        people[name] = {
            "age": {YEAR: 45 + i},
            "is_household_head": {YEAR: i == 0},
            "is_claimant_or_partner": {YEAR: True},
            "council_tax_reduction_liable_person": {YEAR: True},
            "in_HE": {YEAR: arrangement == "student" and i == 1},
        }
        if i == 2 and couple:
            families["resident_0"]["members"].append(name)
            families["resident_0"]["is_married"] = {YEAR: arrangement == "married"}
        else:
            families[name] = {
                "members": [name],
                "would_claim_council_tax_reduction": {YEAR: True},
                "would_claim_uc": {YEAR: False},
            }
    people["adult"] = {
        "age": {YEAR: 25},
        "is_claimant_or_partner": {YEAR: True},
        "council_tax_reduction_liable_person": {YEAR: False},
        "employment_income": {YEAR: weekly_pay * 52},
        "weekly_hours": {YEAR: 35 if weekly_pay else 0},
        "pays_rent_to_householder": {YEAR: lodger},
        "householder_rent_agreement_type": {
            YEAR: "COMMERCIAL" if lodger else "UNKNOWN"
        },
    }
    families["adult"] = {
        "members": ["adult"],
        "would_claim_uc": {YEAR: False},
        "non_dependant_normally_resides_with": {YEAR: residence},
    }
    home = {
        "members": list(people),
        "country": {YEAR: country},
        "local_authority": {YEAR: council},
        "council_tax": {YEAR: bill},
        "savings": {YEAR: 0},
    }
    sim = Simulation(
        situation={"people": people, "benunits": families, "households": {"home": home}}
    )
    awards = sim.calculate("simulated_council_tax_reduction_benunit", YEAR)
    prefix = f"{council.lower()}_" if country == "ENGLAND" else ""
    deductions = sim.calculate(
        f"{prefix}council_tax_reduction_non_dep_deductions", YEAR
    )

    # A commercial lodger pays the head alone. An excluded student cannot
    # bear a deduction. Neither changes whom the adult lives with.
    annual = 52 * rates[bisect_right(thresholds, weekly_pay)]
    hosts = []
    if residence != OTHERS and not lodger:
        hosts.append(0)
    if residence != HEAD and arrangement != "student":
        hosts.append(1)
        if arrangement == "three owners":
            hosts.append(2)

    # Para (5) of each national provision and Merton para 30(5) divide by
    # independently liable hosts. Each claim bears one part. Oxford para 45
    # counts a married couple once only for their own claim.
    expected = [0.0] * len(families)
    for host in hosts:
        divisor = len(hosts)
        if len(hosts) > 1 and couple and 0 in hosts:
            own_spouse = council == "OXFORD" and arrangement == "married" and host == 0
            if not own_spouse:
                divisor += 1
        expected[host] = annual / divisor
    assert deductions.tolist() == pytest.approx(expected, abs=0.01)
    assert awards.sum() <= bill + 0.01
    assert deductions.sum() <= annual + 0.01
    assert (deductions >= 0).all()
