"""Class U uses the liability entered for this home and this year only."""

import pytest

from policyengine_uk import Simulation


@pytest.mark.parametrize("year", [2018, 2019, 2025, 2026])
def test_owner_liability_and_neighbours(year):
    people, benunits, households = {}, {}, {}
    expected = []

    def home(region, tenants, bill, amount=1800):
        key = str(len(expected))
        members = []
        for age, kind, liable in tenants:
            name = f"p{len(people)}"
            members.append(name)
            facts = {"age": {year: age}}
            if kind == "impaired":
                facts["council_tax_liability_disregard_category"] = {
                    year: "SEVERELY_MENTALLY_IMPAIRED"
                }
            if kind == "student":
                facts["is_relevant_person_for_council_tax_exemption"] = {year: True}
            if liable is not None:
                facts["council_tax_reduction_liable_person"] = {year: liable}
            people[name] = facts
            benunits[name] = {"members": [name]}
        households[key] = {
            "members": members,
            "region": {year: region},
            "council_tax_band": {year: "D"},
            "council_tax_band_d_amount": {year: amount},
        }
        expected.append(bill)

    tenant = (41, "impaired", False)
    for amount in (1799.99, 1800, 1800.01):
        home("SOUTH_EAST", [tenant], amount / 2, amount)
    home("SOUTH_EAST", [(41, "impaired", None)], 0)
    home("SOUTH_EAST", [(41, "impaired", None), tenant], 0)
    home("SOUTH_EAST", [tenant, (48, "impaired", True)], 0)
    home("SOUTH_EAST", [tenant, (24, "student", False)], 0)
    home("SOUTH_EAST", [tenant, (25, "adult", False)], 1350)
    home("SOUTH_EAST", [(17, "impaired", False)], 0)
    home("SOUTH_EAST", [(18, "impaired", False)], 900)
    home("WALES", [tenant], 900 if year < 2026 else 0)
    # A student is not proof of a care leaver. The baby prevents Class U.
    for age in (24, 25):
        home("WALES", [tenant, (age, "student", False), (0, "baby", None)], 900)
    home("SCOTLAND", [tenant], 0)
    home("NORTHERN_IRELAND", [tenant], 0)

    simulation = Simulation(
        situation={"people": people, "benunits": benunits, "households": households}
    )
    bills = simulation.calculate("simulated_council_tax_less_discounts", year)
    assert list(bills) == pytest.approx(expected, abs=0.01)


def test_later_liability_array_replaces_omissions():
    simulation = Simulation(
        situation={
            "people": {
                "a": {"council_tax_reduction_liable_person": {2025: False}},
                "b": {},
            },
            "benunits": {"a": {"members": ["a"]}, "b": {"members": ["b"]}},
            "households": {"a": {"members": ["a"]}, "b": {"members": ["b"]}},
        }
    )
    simulation.set_input("age", 2025, [41, 48])
    simulation.set_input("region", 2025, ["SOUTH_EAST", "SOUTH_EAST"])
    simulation.set_input(
        "council_tax_liability_disregard_category",
        2025,
        ["SEVERELY_MENTALLY_IMPAIRED"] * 2,
    )
    simulation.set_input("council_tax_reduction_liable_person", 2025, [False, False])
    assert not simulation.calculate("is_council_tax_exempt_dwelling", 2025).any()
