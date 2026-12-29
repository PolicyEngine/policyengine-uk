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
    # independently liable hosts. Oxford para 45 counts the head and
    # their partner once in their own claim and twice in the sharer's.
    couple_shares = len(hosts) > 1 and couple and 0 in hosts
    expected = [0.0] * len(families)
    for host in hosts:
        divisor = len(hosts)
        if couple_shares and not (council == "OXFORD" and host == 0):
            divisor += 1
        expected[host] = annual / divisor
    assert deductions.tolist() == pytest.approx(expected, abs=0.01)
    assert awards.sum() <= bill + 0.01
    assert deductions.sum() <= annual + 0.01
    assert (deductions >= 0).all()


def test_school_leaver_costs_the_other_owner_by_their_pay():
    """A penny below, at and above each limit. The leaver's own family pays none."""
    people, families, homes, expected = {}, {}, {}, []
    for council, (country, limits, rates) in SCALES.items():
        for pay in [0.0] + [
            limit + penny for limit in limits for penny in (-0.01, 0, 0.01)
        ]:
            n = len(homes)
            people[f"head_{n}"] = {"age": {YEAR: 47}, "is_household_head": {YEAR: True}}
            people[f"owner_{n}"] = {"age": {YEAR: 43}}
            people[f"leaver_{n}"] = {
                "age": {YEAR: 18},
                "is_claimant_or_partner": {YEAR: False},
                "current_education": {YEAR: "NOT_IN_EDUCATION"},
                "is_before_child_benefit_terminal_date": {YEAR: True},
                "employment_income": {YEAR: round(pay * 52, 2)},
                "weekly_hours": {YEAR: 20 if pay else 0},
            }
            for name, members in (("head", ["head"]), ("owner", ["owner", "leaver"])):
                people[f"{name}_{n}"]["is_claimant_or_partner"] = {YEAR: True}
                families[f"{name}_{n}"] = {
                    "members": [f"{member}_{n}" for member in members],
                    "would_claim_council_tax_reduction": {YEAR: True},
                    "would_claim_uc": {YEAR: False},
                    "would_claim_child_benefit": {YEAR: False},
                }
            homes[f"home_{n}"] = {
                "members": [f"head_{n}", f"owner_{n}", f"leaver_{n}"],
                "country": {YEAR: country},
                "local_authority": {YEAR: council},
                "council_tax": {YEAR: 4_000},
                "savings": {YEAR: 0},
            }
            band = bisect_right([round(limit, 2) for limit in limits], round(pay, 2))
            expected += [2_000 - 52 * rates[band], 2_000]
    for person in people:
        people[person]["council_tax_reduction_liable_person"] = {
            YEAR: not person.startswith("leaver")
        }
    sim = Simulation(
        situation={"people": people, "benunits": families, "households": homes}
    )
    awards = sim.calculate("simulated_council_tax_reduction_benunit", YEAR)
    assert awards.tolist() == pytest.approx(expected, abs=0.01)


@pytest.mark.parametrize("council", ["MERTON", "NEWHAM", "CITY_OF_EDINBURGH"])
@pytest.mark.parametrize("student", [False, True])
def test_who_counts_has_an_answer_in_2012_to_2014(council, student):
    """Pension Credit's mixed-age rules have no values in these years. Neither
    the lodger's status nor their nil deduction may ask for them."""
    situation = {
        "people": {
            "head": {"age": {2012: 52}, "is_household_head": {2012: True}},
            "lodger": {
                "age": {2012: 25},
                "pays_rent_to_householder": {2012: True},
                "householder_rent_agreement_type": {2012: "COMMERCIAL"},
            },
            "tenant": {"age": {2012: 70 if student else 42}, "in_HE": {2012: student}},
        },
        "benunits": {
            "first": {"members": ["head", "lodger"]},
            "second": {
                "members": ["tenant"],
                "liable_for_share_of_household_rent": {2012: True},
            },
        },
        "households": {
            "home": {
                "members": ["head", "lodger", "tenant"],
                "country": {2012: "SCOTLAND" if "CITY" in council else "ENGLAND"},
                "local_authority": {2012: council},
            }
        },
    }
    for name, role in (("head", False), ("lodger", True), ("tenant", True)):
        situation["people"][name]["is_claimant_or_partner"] = {2012: role}
    sim = Simulation(situation=situation)
    prefix = "" if "CITY" in council else f"{council.lower()}_"
    for year in (2012, 2013, 2014):
        name = "is_benefit_unit_non_dependant_for_council_tax_reduction"
        assert sim.calculate(name, year).tolist() == [0, 1, 0]
        if student:
            continue  # a student of pension age needs the pensioner test
        name = "council_tax_reduction_individual_non_dep_deduction_eligible"
        assert sim.calculate(name, year).tolist() == [0, 1, 0]
        name = f"{prefix}council_tax_reduction_individual_non_dep_deduction"
        assert sim.calculate(name, year).tolist() == [0, 0, 0]
