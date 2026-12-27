"""Throwaway look at made-up homes, not for merging."""

import pytest

from policyengine_uk import Simulation

A = {"maid": ("SOUTH_EAST", "MAIDSTONE"), "belf": ("NORTHERN_IRELAND", "BELFAST")}
NAMES = ["housing_benefit", "warm_home_discount", "housing_benefit_applicable_income", "housing_benefit_applicable_amount"]


def test_named():
    gap = dict(age=40, is_household_head=True, housing_benefit_reported=1, is_housing_benefit_approved_foster_parent_without_placement=True)
    cases = {
        "sda2018": (2018, "maid", dict(sda_reported=4641, private_pension_income=4000), {}, True, 21000),
        "ib2016": (2016, "maid", dict(incapacity_benefit_reported=5400, private_pension_income=4000), {}, True, 21000),
        "carer2024": (2024, "belf", dict(care_hours=40, employment_income=7800), {}, True, 21000),
        "credits2024": (2024, "maid", dict(private_pension_income=8000), {"housing_benefit_claimant_has_limited_capability_for_work": True}, True, 21000),
        "temp2026": (2026, "belf", dict(is_blind=True, employment_income=7100), {"in_specified_or_temporary_accommodation": True}, True, 21000),
        "whd2024": (2024, "maid", dict(employment_income=21500), {}, True, 21000),
        "whd2018": (2018, "maid", dict(employment_income=21500), {}, True, 21000),
        "blind2024": (2024, "maid", dict(is_blind=True, employment_income=14500), {}, True, 21000),
    }
    lines = []
    for name, (year, area, facts, unit, whd, rent) in cases.items():
        y = lambda v: {year: v}
        row = []
        for entry in (-1, 0):
            sim = Simulation(situation={
                "people": {"a": {k: y(v) for k, v in {**gap, **facts}.items()}},
                "benunits": {"f": {"members": ["a"], **{k: y(v) for k, v in dict(claims_universal_credit=False, housing_benefit_shares_accommodation=False, **unit).items()}}},
                "households": {"h": {"members": ["a"], **{k: y(v) for k, v in dict(region=A[area][0], brma=A[area][1], tenure_type="RENT_PRIVATELY", rent=rent,
                                                                                would_receive_warm_home_discount=whd, housing_benefit_unused_bedrooms=entry).items()}}}})
            row.append(" ".join(f"{float(sim.calculate(n, year)[0]):.2f}" for n in NAMES))
        lines.append(f"%{name}% " + " | ".join(row))
    # a care leaver of 24 with the exemption: the discount can start with the award
    y = lambda v: {2024: v}
    row = []
    for other in (False, True):
        sim = Simulation(situation={
            "people": {"a": {k: y(v) for k, v in dict(age=24, is_household_head=True, housing_benefit_reported=1, employment_income=16000).items()}},
            "benunits": {"f": {"members": ["a"], "claims_universal_credit": y(False), "housing_benefit_shares_accommodation": y(False), "has_other_housing_benefit_shared_rate_exemption": y(other)}},
            "households": {"h": {"members": ["a"], **{k: y(v) for k, v in dict(region="SOUTH_EAST", brma="MAIDSTONE", tenure_type="RENT_PRIVATELY", rent=21000, would_receive_warm_home_discount=True).items()}}}})
        row.append(" ".join(f"{float(sim.calculate(n, 2024)[0]):.2f}" for n in NAMES))
    lines.append("%leaver24% " + " | ".join(row))
    pytest.fail("\n" + "\n".join(lines), pytrace=False)
