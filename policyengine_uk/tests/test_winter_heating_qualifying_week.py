import pytest

from policyengine_uk import Simulation


@pytest.mark.parametrize(
    "country, payment, lower, higher",
    [
        ("ENGLAND", "winter_fuel_payment", 200, 300),
        ("SCOTLAND", "pension_age_winter_heating_payment", 211.15, 316.70),
        ("NORTHERN_IRELAND", "winter_fuel_payment", 200, 300),
    ],
)
def test_winter_heating_uses_age_by_the_end_of_the_qualifying_week(
    country, payment, lower, higher
):
    year = 2026
    people = {
        # These claimants reach State Pension age at 66 years and three months.
        "reaches_pension_age_on_sunday": (66, 19600627),
        "reaches_pension_age_on_monday": (66, 19600628),
        "turns_80_on_sunday": (80, 19460927),
        "turns_80_on_monday": (80, 19460928),
        "age_only": (80, None),
    }
    situation = {"people": {}, "benunits": {}, "households": {}}
    for identifier, (age, birth_date) in people.items():
        person = {"age": {year: age}, "is_male": {year: True}}
        if birth_date is not None:
            person["date_of_birth"] = {year: birth_date}
        situation["people"][identifier] = person
        situation["benunits"][identifier] = {
            "members": [identifier],
            "would_claim_pc": {year: False},
        }
        situation["households"][identifier] = {
            "members": [identifier],
            "country": {year: country},
        }
    sim = Simulation(situation=situation)
    assert sim.calculate(payment, year).tolist() == pytest.approx(
        [lower, 0, higher, lower, higher]
    )


@pytest.mark.parametrize(
    "country, payment, lower, higher",
    [
        ("ENGLAND", "winter_fuel_payment", 200, 300),
        ("SCOTLAND", "pension_age_winter_heating_payment", 211.15, 316.70),
    ],
)
def test_winter_heating_age_override_applies_only_to_the_person_supplied(
    country, payment, lower, higher
):
    year = 2026
    people = {
        "reaches_pension_age_on_sunday": {
            "age": {year: 66},
            "is_male": {year: True},
            "date_of_birth": {year: 19600627},
        },
        "supplies_pension_age_status": {"age": {year: 80}, "is_SP_age": {year: True}},
    }
    sim = Simulation(
        situation={
            "people": people,
            "benunits": {
                name: {"members": [name], "would_claim_pc": {year: False}}
                for name in people
            },
            "households": {
                name: {"members": [name], "country": {year: country}} for name in people
            },
        }
    )
    assert sim.calculate(payment, year).tolist() == pytest.approx([lower, higher])


def test_an_explicit_false_status_preserves_other_annual_age_proxies():
    year = 2026
    sim = Simulation(
        situation={
            "people": {
                "overridden": {
                    "age": {year: 80},
                    "date_of_birth": {year: 19460101},
                    "is_SP_age": {year: False},
                },
                "annual_proxy": {"age": {year: 80}},
            },
            "benunits": {
                name: {"members": [name], "would_claim_pc": {year: False}}
                for name in ("overridden", "annual_proxy")
            },
            "households": {
                name: {"members": [name], "country": {year: "ENGLAND"}}
                for name in ("overridden", "annual_proxy")
            },
        }
    )
    payment = "winter_fuel_payment"
    assert sim.calculate(payment, year).tolist() == [0, 300]

    clone = sim.clone()
    clone.set_input("is_SP_age", year, [True, False])
    assert clone.calculate(payment, year).tolist() == [300, 0]
    assert sim.calculate(payment, year).tolist() == [0, 300]


@pytest.mark.parametrize(
    "country, payment, shared",
    [
        ("ENGLAND", "winter_fuel_payment", 100),
        ("NORTHERN_IRELAND", "winter_fuel_payment", 100),
        ("SCOTLAND", "pension_age_winter_heating_payment", 105.55),
    ],
)
def test_winter_heating_sharing_uses_both_partners_ages_in_the_qualifying_week(
    country, payment, shared
):
    year = 2026
    sim = Simulation(
        situation={
            "people": {
                "claimant": {"age": {year: 80}, "date_of_birth": {year: 19460928}},
                "partner": {"age": {year: 76}, "date_of_birth": {year: 19500101}},
            },
            "benunits": {
                "couple": {
                    "members": ["claimant", "partner"],
                    "would_claim_pc": {year: False},
                }
            },
            "households": {
                "home": {
                    "members": ["claimant", "partner"],
                    "country": {year: country},
                }
            },
        }
    )
    assert sim.calculate(payment, year).tolist() == pytest.approx([shared, shared])
