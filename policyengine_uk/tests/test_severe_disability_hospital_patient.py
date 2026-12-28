"""An adult who has been in hospital for more than 52 weeks no longer resides
with a severely disabled claimant (HB Regs 2006 Sch 3 para 14, SPC Regs 2002
Sch I para 1, ESA Regs 2008 reg 71), so the claimant's severe disability
amounts are the same as when that adult isn't listed in the home."""

import copy

import pytest

from policyengine_uk import Simulation

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")

AMOUNTS = [
    "severe_disability_premium",
    "housing_benefit_severe_disability_premium",
    "council_tax_reduction_severe_disability_premium",
    "council_tax_reduction_pensioner_severe_disability_premium",
    "council_tax_reduction_premiums",
    "severe_disability_minimum_guarantee_addition",
]
RESIDENT_TESTS = [
    "has_non_dependant_for_severe_disability_premium",
    "has_non_dependant_for_council_tax_reduction_severe_disability_premium",
    "esa_income_severe_disability_non_dependant",
]
PLACES = [
    ("SOUTH_EAST", "MAIDSTONE"),
    ("LONDON", "MERTON"),
    ("LONDON", "NEWHAM"),
    ("SOUTH_EAST", "OXFORD"),
    ("SCOTLAND", "GLASGOW_CITY"),
    ("WALES", "CARDIFF"),
    ("NORTHERN_IRELAND", "BELFAST"),
]


def home(age, place, year, brother=None, own_family=True):
    region, council = place
    data = {
        "people": {
            "claimant": {
                "age": {year: age},
                "is_household_head": {year: True},
                "is_disabled_for_benefits": {year: True},
                "pip_dl": {year: 3_842.80},
            }
        },
        "benunits": {
            "claimant_unit": {
                "members": ["claimant"],
                "would_claim_uc": {year: False},
            }
        },
        "households": {
            "home": {
                "members": ["claimant"],
                "region": {year: region},
                "local_authority": {year: council},
                "tenure_type": {year: "RENT_FROM_COUNCIL"},
                "rent": {year: 6_000},
                "council_tax": {year: 1_500},
                "num_bedrooms": {year: 2},
            }
        },
    }
    if brother is not None:
        data["people"]["brother"] = {
            "age": {year: 33},
            "current_education": {year: "NOT_IN_EDUCATION"},
            "is_hospital_patient_for_over_52_weeks": {year: brother == "patient"},
        }
        data["households"]["home"]["members"].append("brother")
        if own_family:
            data["benunits"]["brother_unit"] = {
                "members": ["brother"],
                "would_claim_uc": {year: False},
            }
        else:
            data["people"]["claimant"]["is_claimant_or_partner"] = {year: True}
            data["people"]["brother"]["is_claimant_or_partner"] = {year: False}
            data["benunits"]["claimant_unit"]["members"].append("brother")
    return data


def first(data, name, year):
    return float(Simulation(situation=copy.deepcopy(data)).calculate(name, year)[0])


@pytest.mark.parametrize("place", PLACES, ids=lambda place: place[1])
@pytest.mark.parametrize("age", [40, 70])
def test_patient_counts_like_someone_who_left(age, place):
    year = 2026
    alone = Simulation(situation=home(age, place, year))
    for own_family in [True, False]:
        patient = Simulation(situation=home(age, place, year, "patient", own_family))
        for name in AMOUNTS + RESIDENT_TESTS:
            expected = float(alone.calculate(name, year)[0])
            actual = float(patient.calculate(name, year)[0])
            assert actual == pytest.approx(expected, abs=0.01), (name, own_family)


@pytest.mark.parametrize("year", [2015, 2019, 2023, 2026])
def test_premium_in_each_year(year):
    place = ("SOUTH_EAST", "MAIDSTONE")
    rate = {2015: 61.85, 2019: 65.85, 2023: 76.4, 2026: 86.05}[year]
    name = "housing_benefit_severe_disability_premium"
    assert first(home(40, place, year, "patient"), name, year) == pytest.approx(
        rate * 52, abs=0.01
    )
    # A brother who lives at home still bars it.
    assert first(home(40, place, year, "at home"), name, year) == 0


def test_council_tenant_with_an_absent_brother():
    # 2025-26: applicable amount (92.05 + 43.20 + 82.90) * 52 = 11,343.80, more
    # than the income of 9,880. One spare bedroom takes 14% off 6,000.
    year = 2025
    data = home(40, ("SOUTH_EAST", "MAIDSTONE"), year, "patient")
    data["people"]["claimant"]["housing_benefit_reported"] = {year: 5_000}
    for unit in data["benunits"].values():
        unit["claims_all_entitled_benefits"] = {year: False}
    data["benunits"]["claimant_unit"]["housing_benefit_applicable_income"] = {
        year: 9_880
    }
    assert first(data, "housing_benefit_severe_disability_premium", year) == (
        pytest.approx(4_310.80, abs=0.01)
    )
    assert first(data, "housing_benefit_entitlement", year) == pytest.approx(
        5_160, abs=0.01
    )


@pytest.mark.parametrize("age,brother", [(70, "patient"), (70, "at home")])
def test_pension_credit_addition(age, brother):
    year = 2026
    data = home(age, ("SOUTH_EAST", "MAIDSTONE"), year, brother)
    amount = first(data, "severe_disability_minimum_guarantee_addition", year)
    assert (amount > 0) == (brother == "patient")
