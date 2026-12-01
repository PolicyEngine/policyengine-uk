import pytest

from policyengine_uk import Simulation


ELIGIBILITY = "gov.dwp.winter_fuel_payment.eligibility"
COUNTRIES = ["ENGLAND", "WALES", "NORTHERN_IRELAND", "SCOTLAND"]


@pytest.mark.parametrize(
    "year, payment, scottish_payment",
    [(2023, 200, 0), (2024, 0, 200), (2025, 0, 203.4), (2026, 0, 211.15)],
)
def test_scottish_residence_follows_the_scheme_for_the_qualifying_year(
    year, payment, scottish_payment
):
    sim = Simulation(
        situation={
            "people": {"person": {"age": {year: 70}}},
            "benunits": {
                "unit": {"members": ["person"], "pension_credit": {year: 100}}
            },
            "households": {
                "home": {"members": ["person"], "country": {year: "SCOTLAND"}}
            },
        },
        reform={f"{ELIGIBILITY}.countries": {f"{year}-01-01.2100-12-31": COUNTRIES}},
    )
    assert sim.calculate("winter_fuel_payment", year)[0] == payment
    assert sim.calculate("is_on_winter_fuel_payment_relevant_benefit", year)[0] == (
        year < 2024
    )
    assert sim.calculate("pawhp", year)[0] == pytest.approx(scottish_payment)


@pytest.mark.parametrize("country, payment", [("ENGLAND", 300), ("SCOTLAND", 0)])
def test_tax_credit_reform_counts_only_in_the_winter_fuel_payment_area(
    country, payment
):
    year = 2026
    sim = Simulation(
        situation={
            "people": {
                "claimant": {"age": {year: 78}, "tax_credit_award": {year: 500}},
                "partner": {"age": {year: 82}},
            },
            "benunits": {
                "unit": {
                    "members": ["claimant", "partner"],
                    "would_claim_pc": {year: False},
                }
            },
            "households": {
                "home": {"members": ["claimant", "partner"], "country": {year: country}}
            },
        },
        reform={
            f"{ELIGIBILITY}.minimum_tax_credit_award": {"2026-01-01.2100-12-31": 26}
        },
    )
    assert sim.calculate(
        "is_on_winter_fuel_payment_relevant_benefit", year
    ).tolist() == [
        country == "ENGLAND",
        False,
    ]
    assert sim.calculate("winter_fuel_payment", year).tolist() == [payment, 0]


def test_scottish_charge_ceiling_uses_only_the_scottish_payment():
    year = 2026
    situation = {
        "people": {
            "person": {"age": {year: 70}, "private_pension_income": {year: 40_000}}
        },
        "households": {"home": {"members": ["person"], "country": {year: "SCOTLAND"}}},
    }
    for reform in (
        None,
        {f"{ELIGIBILITY}.countries": {"2026-01-01.2100-12-31": COUNTRIES}},
    ):
        sim = Simulation(situation=situation, reform=reform)
        assert sim.calculate("winter_fuel_payment_charge_ceiling", year)[
            0
        ] == pytest.approx(316.70, abs=0.01)
        assert sim.calculate("winter_fuel_payment", year)[0] == 0
        assert sim.calculate("pawhp", year)[0] == pytest.approx(211.15, abs=0.01)
        assert sim.calculate("winter_fuel_payment_charge", year)[0] == pytest.approx(
            211.15, abs=0.01
        )
        assert sim.calculate("income_tax", year)[0] == pytest.approx(5_762.22, abs=0.01)
