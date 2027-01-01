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


@pytest.mark.parametrize(
    "year, variable, award",
    [
        (2022, "ebr_council_tax_rebate", 150.0000),
        # Circular 11/2026 para 8 counts 30 November 2026, in the year itself.
        (2026, "household_energy_payment", 0.0000),
    ],
)
def test_entries_for_the_day_that_counts(year, variable, award):
    # Circular 2/2022 para 31: the circumstances on 14 February 2022 count.
    # Nobody is liable, and nothing else qualifies, in the year after.
    before = year - 1
    people, benunits, households = {}, {}, {}

    def home(name, age=35, last=None, reduction=None, family=None, own=None, **entries):
        people[name] = {
            "age": {before: age, year: age + 1},
            "employment_income_before_lsr": {before: 24_000, year: 24_000},
            "council_tax_reduction_liable_person": {year: False},
        }
        if last is not None:
            people[name]["council_tax_reduction_liable_person"][before] = last
        for entry, (then, now) in entries.items():
            people[name][entry] = {before: then, year: now}
        benunits[name] = {"members": [name]}
        households[name] = {
            "members": [name],
            "region": {year: "SCOTLAND"},
            "local_authority": {year: "CITY_OF_EDINBURGH"},
            "council_tax_band": {year: "D"},
            "tenure_type": {year: "RENT_PRIVATELY"},
            "rent": {year: 7_200},
        }
        if reduction is not None:
            households[name]["council_tax_reduction"] = {before: reduction, year: 0}
        if family is not None:
            benunits[name]["council_tax_benefit"] = {before: family}
        for entry, value in (own or {}).items():
            households[name].setdefault(entry, {})[before] = value

    student = "is_relevant_person_for_council_tax_exemption"
    category = "council_tax_liability_disregard_category"
    impaired = ("SEVERELY_MENTALLY_IMPAIRED", "NOT_DISREGARDED")
    home("never", last=False)
    home("blank")
    home("liable", last=True)
    home("care_leaver", age=25, last=False, **{student: (True, False)})
    home("young", age=17, last=False)
    home("impaired", last=False, **{category: impaired})
    home("reduction", reduction=500)
    home("no_reduction", reduction=0)
    spouse, reported = (
        "council_tax_liable_only_as_spouse",
        "council_tax_benefit_reported",
    )
    home("spouse", **{spouse: (True, False)})
    home("spouse_now", **{spouse: (False, True)})
    home("family", family=500)
    home("no_family", family=0)
    home("reported", **{reported: (500, 0)})
    home("penny", **{reported: (0.01, 0)})
    home("nothing_reported", **{reported: (0, 0)})
    # LGFA 1992 s.75(2)(a): a resident owner is liable first. Bands A to D
    # only (para 12), also after the disabled band reduction.
    owned = {"tenure_type": "OWNED_OUTRIGHT"}
    reduced = {"has_council_tax_disabled_band_reduction": True}
    home("owner", own={**owned, "council_tax_band": "D"})
    home("owner_h", own={**owned, "council_tax_band": "H"})
    home("owner_reduced", own={**owned, **reduced, "council_tax_band": "E"})
    home("owner_denied", last=False, own={**owned, "council_tax_band": "D"})
    home("owner_no_band", own=owned)
    home("renter", own={"council_tax_band": "D"})
    # A bill for the residents themselves, and none.
    home("billed", own={"council_tax": 1_300})
    home("not_billed", own={"council_tax": 0})
    simulation = Simulation(
        situation={"people": people, "benunits": benunits, "households": households}
    )
    payments = dict(zip(households, simulation.calculate(variable, year), strict=True))
    paid = {"liable", "care_leaver", "young", "impaired", "reduction"}
    paid |= {"spouse", "family", "reported", "penny"}
    paid |= {"owner", "owner_reduced", "billed"}
    assert payments == {name: award if name in paid else 0 for name in households}
