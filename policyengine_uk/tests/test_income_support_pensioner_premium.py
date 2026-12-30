"""Income Support (General) Regulations 1987, Schedule 2, paragraphs 5–15."""

import pytest

from policyengine_uk import Simulation


def test_council_tenants_without_severe_premium():
    simulation = Simulation(
        situation={
            "people": {
                "claimant": {
                    "age": {2025: 60},
                    "income_support_reported": {2025: 1},
                    "dla_sc_category": {2025: "MIDDLE"},
                },
                "partner": {"age": {2025: 70}, "attendance_allowance": {2025: 3832.40}},
            },
            "benunits": {
                "family": {
                    "members": ["claimant", "partner"],
                    "severe_disability_premium": {2025: 0},
                }
            },
            "households": {
                "home": {
                    "members": ["claimant", "partner"],
                    "country": {2025: "ENGLAND"},
                    "tenure_type": {2025: "RENT_FROM_COUNCIL"},
                }
            },
        }
    )
    # (£144.65 + £201.95) × 52 / 12
    amount = simulation.calculate("income_support_applicable_amount", 2025).item()
    assert amount / 12 == pytest.approx(1501.9333, abs=0.001)


@pytest.mark.parametrize(
    "year, age, weekly, carer",
    [
        (2015, 70, 114.85 + 116.00, 0),
        (2019, 75, 114.85 + 140.40, 0),
        (2025, 80, 144.65 + 201.95, 0),
        (2025, 66, 144.65 + 201.95, 46.40),
    ],
)
def test_both_orders_and_working_age_neighbours(year, age, weekly, carer):
    people, families, homes = {}, {}, {}
    for key, ages in [("a", (60, age)), ("b", (age, 60)), ("c", (60, 60))]:
        names = [key + "1", key + "2"]
        for name, years in zip(names, ages):
            people[name] = {
                "age": {year: years},
                "is_claimant_or_partner": {year: True},
                "iidb": {year: 0},
                "is_blind": {year: False},
            }
        families[key] = {
            "members": names,
            "carer_premium": {year: carer * 52},
            "disability_premium": {year: 1000},
        }
        homes[key] = {"members": names}
    simulation = Simulation(
        situation={"people": people, "benunits": families, "households": homes}
    )
    amounts = simulation.calculate("income_support_applicable_amount", year)
    # Only the higher premium survives. Paragraph 6 preserves the carer amount.
    monthly = round((weekly + carer) * 52 / 12, 4)
    basic = 144.65 if year == 2025 else 114.85
    neighbour = round(((basic + carer) * 52 + 1000) / 12, 4)
    assert [float(x) / 12 for x in amounts] == pytest.approx(
        [monthly, monthly, neighbour], abs=0.001
    )


@pytest.mark.parametrize("benefit", ["afcs", "war_widows_pension"])
def test_partner_war_pension_disregard(benefit):
    # Schedule 9 paragraph 16 disregards £10 × 52 per adult.
    people, families, homes = {}, {}, {}
    for i, pension in enumerate([519.99, 520, 520.01, 1040]):
        key = str(i)
        names = [key + "a", key + "b"]
        people[names[0]] = {"age": {2025: 60}}
        people[names[1]] = {"age": {2025: 70}, benefit: {2025: pension}}
        families[key] = {"members": names}
        homes[key] = {"members": names}
    simulation = Simulation(
        situation={"people": people, "benunits": families, "households": homes}
    )
    income = simulation.calculate("income_support_applicable_income", 2025)
    assert income.tolist() == pytest.approx(
        [0.0000, 0.0000, 0.0100, 520.0000], abs=0.001
    )


def test_award_ends_at_couple_amount():
    # (£144.65 + £201.95) × 52 = £18,023.20. Even a fraction of a penny
    # left at equality would incorrectly passport the couple to other benefits.
    people, families, homes = {}, {}, {}
    for i, income in enumerate([18023.19, 18023.20, 18023.21]):
        key = str(i)
        names = [key + "a", key + "b"]
        people[names[0]] = {"age": {2025: 60}}
        people[names[1]] = {"age": {2025: 70}}
        families[key] = {
            "members": names,
            "income_support_eligible": {2025: True},
            "income_support_applicable_income": {2025: income},
        }
        homes[key] = {"members": names}
    simulation = Simulation(
        situation={"people": people, "benunits": families, "households": homes}
    )
    awards = simulation.calculate("income_support_entitlement", 2025)
    assert awards.tolist() == pytest.approx([0.0100, 0.0000, 0.0000], abs=0.001)
    assert awards[1] == 0
