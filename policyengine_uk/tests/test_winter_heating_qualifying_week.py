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
