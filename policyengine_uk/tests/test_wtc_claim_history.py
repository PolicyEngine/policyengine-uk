"""SI 2014/1230 reg 8. An affirmative would_claim_uc records a claim made.

Even a nil UC award can end WTC unless all UC claimants have reached
Pension Credit qualifying age.
"""

import pytest

from policyengine_uk import Simulation


def worker(history=False, choice=None, capital=18_000):
    person = {
        "age": {2024: 35 if history else 61},
        "weekly_hours": {2024: 30 if history else 16},
        "working_tax_credit_reported": {2022: 2_000} if history else {2024: 2_435},
    }
    if history:
        person["employment_income"] = {2024: 5_000}
    else:
        person["self_employment_income"] = {2024: 6_500}
    unit = {
        "members": ["p"],
        "would_claim_WTC": {2024: True},
        "uc_reported_capital": {2024: capital},
    }
    if choice is not None:
        unit["would_claim_uc"] = choice
    home = {
        "members": ["p"],
        "region": {2024: "NORTH_EAST" if history else "WALES"},
        "tenure_type": {2024: "OWNED_OUTRIGHT"},
    }
    return Simulation(
        situation={
            "people": {"p": person},
            "benunits": {"b": unit},
            "households": {"h": home},
        }
    )


def test_omitted_choice_is_no_claim():
    # SI 2002/2005 Sch 2 and SI 2002/2008 reg 7, steps 1-2.
    # £2,435 / 365 rounded up to £6.68 per day.
    assert worker().calculate("working_tax_credit", 2024)[0] == pytest.approx(
        6.68 * 365, abs=0.001
    )


def test_old_report_cannot_revive_terminated_award():
    sim = worker(True, {2022: True, 2023: True, 2024: False}, 0)
    assert sim.calculate("working_tax_credit", 2024)[0] == 0


@pytest.mark.parametrize("reverse", [False, True])
def test_claim_choice_is_local_to_each_family(reverse):
    members = ["worker", "partner"]
    if reverse:
        members.reverse()
    people = {
        name: {
            "age": {2024: 61},
            "weekly_hours": {2024: 0 if name == "partner" else 16},
            "working_tax_credit_reported": {2024: 0 if name == "partner" else 2435},
        }
        for name in [*members, "other"]
    }
    defaults = {
        "uc_reported_capital": {2024: 18_000},
        "would_claim_WTC": {2024: True},
        "would_claim_uc_at_legacy_closure": {2024: True},
        "legacy_benefits_closed": {2024: False},
    }
    sim = Simulation(
        situation={
            "people": people,
            "benunits": {
                "pair": {"members": members, **defaults},
                "single": {
                    "members": ["other"],
                    **defaults,
                    "would_claim_uc": {2024: True},
                },
            },
            "households": {
                "first": {"members": members, "region": {2024: "WALES"}},
                "second": {"members": ["other"], "region": {2024: "SCOTLAND"}},
            },
        }
    )
    assert sim.calculate("wtc_report_closed", 2024).tolist() == [False, True]


@pytest.mark.parametrize("capital", [15_999.99, 16_000, 16_000.01])
def test_entered_claim_ends_award_even_if_over_limit(capital):
    sim = worker(choice={2024: True}, capital=capital)
    assert sim.calculate("working_tax_credit", 2024)[0] == 0


@pytest.mark.parametrize("payment", [0, 0.01, 0.02])
def test_payment_evidences_claim(payment):
    sim = worker(capital=0)
    sim.set_input("universal_credit", 2024, [payment])
    assert sim.calculate("wtc_report_closed", 2024)[0] == (payment > 0)


def carried(age, report, *, partner=None, year=2024, **unit):
    """Facts entered once, before the claim year, and carried forward."""
    adult = {
        "age": age,
        "weekly_hours": {year: 31},
        "self_employment_income": {year: 4_800},
        "working_tax_credit_reported": report,
    }
    people = {"p": adult}
    if partner:
        people |= partner
        adult["child_tax_credit_reported"] = report
    situation = {
        "people": people,
        "benunits": {
            "b": {
                "members": list(people),
                "is_married": {min(age): bool(partner)},
                "uc_reported_capital": {year: 18_000},
                "would_claim_pc": {year: False},
                **unit,
            }
        },
        "households": {
            "h": {
                "members": list(people),
                "region": {min(age): "NORTH_EAST"},
                "tenure_type": {min(age): "OWNED_OUTRIGHT"},
            }
        },
    }
    return Simulation(situation=situation)


def test_payment_counts_with_an_age_entered_earlier():
    # SI 2014/1230 reg 8(2): the claim behind the 2022 payment ended the award.
    sim = carried({2021: 35}, {2021: 1_800})
    sim.set_input("universal_credit_reported", 2022, [3_000])
    assert sim.calculate("tax_credits", 2024)[0] == 0


def test_partners_payment_counts_with_ages_entered_earlier():
    others = {
        "child": {"age": {2021: 7}},
        "partner": {"age": {2021: 34}, "universal_credit_reported": {2022: 3_000}},
        "younger": {"age": {2021: 5}},
    }
    sim = carried({2021: 35}, {2021: 1_800}, partner=others)
    assert sim.calculate("tax_credits", 2024)[0] == 0


@pytest.mark.parametrize("year, award", [(2023, 3231.7800), (2024, 3456.5500)])
def test_pensioner_keeps_award_with_an_age_entered_earlier(year, award):
    # Over the qualifying age at the claim, so reg 8(1)(b) kept the award:
    # (6.23 + 2.60) x 366 and (6.68 + 2.79) x 365.
    sim = carried(
        {2020: 70}, {2020: 1_800}, year=year, would_claim_uc={2021: True, year: False}
    )
    assert sim.calculate("working_tax_credit", year)[0] == pytest.approx(
        award, abs=0.001
    )


def low_paid(year, **unit):
    adult = {
        "age": {year: 35},
        "weekly_hours": {year: 31},
        "employment_income": {year: 1_200},
        "working_tax_credit_reported": {year - 1: 2_000},
    }
    return Simulation(
        situation={
            "people": {"p": adult},
            "benunits": {"b": {"members": ["p"], **unit}},
            "households": {
                "h": {
                    "members": ["p"],
                    "region": {year: "WALES"},
                    "tenure_type": {year: "OWNED_OUTRIGHT"},
                }
            },
        }
    )


@pytest.mark.parametrize("year, award", [(2023, 3764.8800), (2024, 4061.4000)])
@pytest.mark.parametrize(
    "name, value",
    [("uc_migration_claim", "QUALIFYING"), ("uc_migration_from_tax_credits", True)],
)
def test_migration_is_a_claim(year, award, name, value):
    # SI 2014/1230 regs 8 and 48. 12 x (368.74 and 393.45 - 55% x 100).
    sim = low_paid(year, **{name: {year: value}})
    assert sim.calculate("working_tax_credit", year)[0] == 0
    assert sim.calculate("universal_credit", year)[0] == pytest.approx(award, abs=0.001)


@pytest.mark.parametrize(
    "name", ["uc_migration_claim", "uc_migration_from_tax_credits"]
)
def test_earlier_migration_ended_the_award(name):
    value = "QUALIFYING" if name == "uc_migration_claim" else True
    unit = {name: {2023: value}, "would_claim_uc": {2024: False}}
    sim = low_paid(2024, **unit)
    assert sim.calculate("tax_credits", 2024)[0] == 0


@pytest.mark.parametrize("hours, claims", [(0, True), (29.99, True), (30, False)])
def test_no_award_to_keep_without_thirty_hours(hours, claims):
    # SI 2002/2005 reg 4(1). Universal Credit without earnings: 12 x 393.45.
    sim = low_paid(2024)
    sim.set_input("weekly_hours", 2024, [hours])
    sim.set_input("employment_income", 2024, [0])
    assert sim.calculate("claims_universal_credit", 2024)[0] == claims
    assert sim.calculate("universal_credit", 2024)[0] == pytest.approx(
        4721.4000 if claims else 0, abs=0.001
    )


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize(
    "partner_hours, disabled, claims",
    [(7, False, True), (8, False, False), (0, True, False)],
)
def test_parents_who_share_hours(partner_hours, disabled, claims, reverse):
    people = {
        "worker": {
            "age": {2024: 35},
            "weekly_hours": {2024: 16},
            "employment_income": {2024: 1_200},
            "working_tax_credit_reported": {2019: 2_000},
        },
        "partner": {
            "age": {2024: 36},
            "weekly_hours": {2024: partner_hours},
            "is_disabled_for_benefits": {2024: disabled},
        },
        "child": {"age": {2024: 10}},
    }
    members = list(people)[::-1] if reverse else list(people)
    home = {
        "members": members,
        "region": {2024: "WALES"},
        "tenure_type": {2024: "OWNED_OUTRIGHT"},
    }
    sim = Simulation(
        situation={
            "people": {name: people[name] for name in members},
            "benunits": {"b": {"members": members, "is_couple": {2024: True}}},
            "households": {"h": home},
        }
    )
    # SI 2002/2005 reg 4(1): 24 hours together, or 16 beside a disabled
    # partner. Else 12 x (£617.60 + £333.33), earnings below the allowance.
    assert sim.calculate("claims_universal_credit", 2024)[0] == claims
    assert sim.calculate("universal_credit", 2024)[0] == pytest.approx(
        11_411.1600 if claims else 0.0000, abs=0.001
    )


def test_award_that_a_payment_ended_leaves_the_default():
    sim = low_paid(2024)
    sim.set_input("employment_income", 2024, [6_000])
    sim.set_input("universal_credit", 2023, [100])
    # 12 x £393.45 - 55% x £6,000.
    assert sim.calculate("universal_credit", 2024)[0] == pytest.approx(
        1_421.4000, abs=0.001
    )


@pytest.mark.parametrize("age, award", [(63, 0.0000), (64, 3456.5500), (65, 3456.5500)])
def test_earlier_age_grows_until_the_claim(age, award):
    # Two years pass between the entry and the claim of 2021, when the
    # qualifying age was 66.
    choices = {2021: True, 2024: False}
    sim = carried({2019: age}, {2019: 1_800}, would_claim_uc=choices)
    assert sim.calculate("working_tax_credit", 2024)[0] == pytest.approx(
        award, abs=0.001
    )


@pytest.mark.parametrize(
    "name, value",
    [("uc_migration_claim", "QUALIFYING"), ("uc_migration_from_tax_credits", True)],
)
def test_migration_entered_for_a_month(name, value):
    sim = low_paid(2024, **{name: {"2024-05": value}})
    assert sim.calculate("working_tax_credit", 2024)[0] == 0
    # SI 2014/1230 regs 8 and 48. 12 x (393.45 - 55% x 100).
    assert sim.calculate("universal_credit", 2024)[0] == pytest.approx(
        4_061.4000, abs=0.001
    )


def test_explicit_no_without_history():
    sim = worker(choice={2024: False})
    assert sim.calculate("working_tax_credit", 2024)[0] == pytest.approx(
        6.68 * 365, abs=0.001
    )


def test_later_positive_report_is_separate_evidence():
    sim = worker(True, {2022: True, 2023: True, 2024: False}, 0)
    sim.set_input("working_tax_credit_reported", 2024, [2_000])
    assert not sim.calculate("wtc_report_closed", 2024)[0]


def test_prior_payment_closes_carried_report():
    sim = worker(True, {2024: False}, 0)
    sim.set_input("universal_credit", 2023, [100])
    assert sim.calculate("wtc_report_closed", 2024)[0]


@pytest.mark.parametrize("as_frame", [False, True])
@pytest.mark.parametrize(
    "year, single, couple",
    [
        # SI 2002/2005 Sch 2 and SI 2002/2008 reg 7, steps 1-2.
        # Round basic, 30-hour and second adult elements up separately.
        # (6.23 + 2.60 [+ 6.40]) * 366 and (6.68 + 2.79 [+ 6.85]) * 365.
        (2023, 3231.7800, 5574.1800),
        (2024, 3456.5500, 5956.8000),
    ],
)
def test_report_without_claim_pays_only_wtc(year, single, couple, as_frame):
    from policyengine_uk.tests.test_claims_all_entitled_benefits import (
        legacy_families,
        mock_dataset,
    )

    families = [
        dict(
            age=30,
            hours=30,
            earnings=5_000,
            reports={"working_tax_credit_reported"},
            children=2 if kind == "couple" else 0,
            renter=kind == "tenant",
        )
        for _ in range(2)
        for kind in ("worker", "couple", "tenant")
    ]
    situation = legacy_families(families, year)
    for i, home in enumerate(situation["households"].values()):
        home["region"][year] = "NORTH_EAST" if i < 3 else "NORTHERN_IRELAND"
        if families[i]["children"]:
            partner = f"partner_{i}"
            situation["people"][partner] = {"age": {year: 32}}
            members = [*home["members"], partner]
            home["members"] = situation["benunits"][f"bu_{i}"]["members"] = members
    # An older non-dependant's Pension Credit can depend on tax credits.
    situation["people"]["older"] = {"age": {year: 72}}
    situation["benunits"]["older"] = {"members": ["older"]}
    tenant = situation["households"]["hh_2"]
    tenant["members"] = [*tenant["members"], "older"]
    if as_frame:
        sim = Simulation(dataset=mock_dataset(situation, year))
    else:
        sim = Simulation(situation=situation)
    # Calculating tax credits first used to recurse via UC housing costs.
    expected = pytest.approx([single, couple, single] * 2 + [0.0000], abs=0.001)
    assert sim.calculate("tax_credits", year) == expected
    assert sim.calculate("working_tax_credit", year) == expected
    assert not sim.calculate("universal_credit", year).any()
