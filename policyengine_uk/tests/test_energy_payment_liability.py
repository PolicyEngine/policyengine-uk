"""Scottish circulars 2/2022 paras 12–15 and 11/2026 paras 2–3, 13–15."""

import pytest

from policyengine_uk import Simulation


@pytest.mark.parametrize(
    "year, variable, award",
    [
        (2022, "ebr_council_tax_rebate", 150.0000),
        (2026, "household_energy_payment", 100.0000),
    ],
)
def test_edinburgh_resident_liability(year, variable, award):
    people, benunits, households = {}, {}, {}

    def home(name, answers, band="D", reduced=False, exempt=False, ctr=0):
        members = []
        for i, answer in enumerate(answers):
            person = f"{name}_{i}"
            members.append(person)
            people[person] = {"age": {year: 30 + i}}
            if answer is not None:
                people[person]["council_tax_reduction_liable_person"] = {year: answer}
            benunits[person] = {"members": [person]}
        households[name] = {
            "members": members,
            "region": {year: "SCOTLAND"},
            "local_authority": {year: "CITY_OF_EDINBURGH"},
            "council_tax_band": {year: band},
            "has_council_tax_disabled_band_reduction": {year: reduced},
            "council_tax_reduction": {year: ctr},
            "is_council_tax_exempt_dwelling": {year: exempt},
        }

    home("landlord", [False] * 3)
    home("tenants", [True] * 3)
    home("omitted", [None, None])
    home("first", [True, False])
    home("last", [False, True])
    home("missing_first", [None, False])
    home("missing_last", [False, None])
    home("reduced_landlord", [False], "E", reduced=True)
    home("reduced_tenant", [True], "E", reduced=True)
    home("exempt", [False], exempt=True)
    home("reduction_recipient", [False], "F", ctr=1)
    home("child", [False, False])
    people["child_1"]["age"] = {year: 17}
    home("adult", [False, True])
    people["adult_1"]["age"] = {year: 18}
    simulation = Simulation(
        situation={"people": people, "benunits": benunits, "households": households}
    )
    payments = simulation.calculate(variable, year)
    unpaid = {"landlord", "reduced_landlord", "child"}
    for name, payment in zip(households, payments, strict=True):
        expected = 0.0000 if name in unpaid else award
        assert payment == expected, name


@pytest.mark.parametrize(
    "year, variable, award",
    [
        (2022, "ebr_council_tax_rebate", 150.0000),
        (2026, "household_energy_payment", 0.0000),
    ],
)
def test_edinburgh_refuge(year, variable, award):
    # Circular 2/2022 para 18 protects the resident even without liability.
    # Circular 11/2026 has no corresponding route.
    people, benunits, households = {}, {}, {}

    def home(name, entries, band="D", reduced=False):
        members = []
        for i, entry in enumerate(entries):
            person = f"{name}_{i}"
            members.append(person)
            people[person] = {
                "age": {year: 34},
                "employment_income_before_lsr": {year: 12000},
                "council_tax_reduction_liable_person": {year: False},
            }
            benunits[person] = {"members": [person]}
            if entry is not None:
                benunits[person]["in_specified_or_temporary_accommodation"] = {
                    year: entry
                }
        households[name] = {
            "members": members,
            "region": {year: "SCOTLAND"},
            "local_authority": {year: "CITY_OF_EDINBURGH"},
            "council_tax_band": {year: band},
            "tenure_type": {year: "RENT_PRIVATELY"},
            "rent": {year: 7200},
        }
        if reduced:
            households[name]["has_council_tax_disabled_band_reduction"] = {year: True}

    home("refuge", [True])
    home("ordinary", [None])
    home("default", [False])
    home("first", [True, None])
    home("last", [None, True])
    # Preserve the existing band boundary until a separate route is modelled.
    home("above", [True], "E")
    home("reduced", [True], "E", reduced=True)
    # In the refuge on the day that counts, 14 February 2022, and out of it
    # in the year after (paras 18 and 31).
    home("left", [False])
    benunits["left_0"]["in_specified_or_temporary_accommodation"][year - 1] = True
    simulation = Simulation(
        situation={"people": people, "benunits": benunits, "households": households}
    )
    payments = simulation.calculate(variable, year)
    paid, nothing = award, 0.0000
    assert list(payments) == [
        *[paid, nothing, nothing, paid, paid, nothing, paid, paid]
    ]
