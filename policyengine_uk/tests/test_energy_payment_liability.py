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
    home("child", [False, True])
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
