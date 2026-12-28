"""Income Support (General) Regulations 1987, Schedules 2 and 8."""

import pytest

from policyengine_uk import Simulation


def family(adult, other_age=3, partner=None, year=2024, country="ENGLAND"):
    people = {"adult": {"age": 35, "income_support_reported": 4706, **adult}}
    if other_age:
        people["other"] = {"age": other_age, **(partner or {})}
    return Simulation(
        situation={
            "people": {
                name: {key: {year: value} for key, value in values.items()}
                for name, values in people.items()
            },
            "benunits": {
                "family": {
                    "members": list(people),
                    "would_claim_IS": {year: True},
                    "would_claim_uc": {year: False},
                    "would_claim_pc": {year: False},
                }
            },
            "households": {
                "home": {"members": list(people), "country": {year: country}}
            },
        }
    )


@pytest.mark.parametrize(
    "facts",
    [
        {"pip_m": 1},
        {"pip_dl": 1},
        {"armed_forces_independence_payment": 1},
        {"attendance_allowance": 1},
        {"is_blind": True},
        {"pip_dl": 1, "pip_m": 1},
    ],
)
def test_one_adult_premium(facts):
    # Add the separate severe (£81.50) and enhanced (£20.85) weekly premiums.
    severe = any(
        k in facts
        for k in ("pip_dl", "attendance_allowance", "armed_forces_independence_payment")
    )
    enhanced = "armed_forces_independence_payment" in facts
    expected = 4612.40 + 52 * (81.50 * severe + 20.85 * enhanced)
    sim = family({"iidb": 2303.60, **facts})
    assert sim.calculate("income_support", 2024).item() == pytest.approx(
        expected, abs=0.01
    )
    couple = family({"iidb": 1}, 36, facts)
    assert couple.calculate("income_support_disability_premium", 2024).item() == (
        pytest.approx(60.60 * 52, abs=0.01)
    )


@pytest.mark.parametrize("term, expected", [(1, 2916), (0, 706), (-1, 1706)])
def test_incapacity_benefit_term(term, expected):
    # £4,706 less £3,000. Only known terms activate IIDB and only long adds £2,210.
    facts = {"iidb": 1000, "incapacity_benefit": 3000}
    if term >= 0:
        facts["incapacity_benefit_long_term"] = term
    assert family(facts).calculate("income_support", 2024).item() == pytest.approx(
        expected, abs=0.01
    )


@pytest.mark.parametrize("year, weekly", [(2021, 0), (2022, 36.20)])
def test_scottish_adp_start(year, weekly):
    sim = family(
        {
            "iidb": 1,
            "has_transferred_to_adp": True,
            "adp_mobility_category": "STANDARD",
        },
        year=year,
        country="SCOTLAND",
    )
    assert sim.calculate(
        "income_support_disability_premium", year
    ).item() == pytest.approx(weekly * 52, abs=0.01)


def test_partner_long_term_incapacity_benefit():
    sim = family(
        {"iidb": 1}, 36, {"incapacity_benefit": 3000, "incapacity_benefit_long_term": 1}
    )
    assert sim.calculate(
        "income_support_disability_premium", 2024
    ).item() == pytest.approx(60.60 * 52, abs=0.01)


@pytest.mark.parametrize(
    "payment, expected", [({"afcs": 1040}, 2298.40), ({"iidb": 230}, 2588.40)]
)
def test_carer_award(payment, expected):
    # £4,706 + £2,371.20 premium - £4,258.80 allowance - countable payment.
    sim = family(
        {
            "care_hours": 35,
            "carers_allowance": 4258.80,
            "employment_income": 1040,
            **payment,
        },
        None,
    )
    assert sim.calculate("income_support", 2024).item() == pytest.approx(
        expected, abs=0.01
    )


@pytest.mark.parametrize(
    "earnings, partner_pay, two_carers, disabled, expected",
    [
        (1039, None, False, False, 1039),
        (1041, None, False, False, 1040),
        (0, 1500, False, False, 520),
        (600, 500, False, False, 860),
        (800, 500, False, False, 1040),
        (600, 439, True, False, 1039),
        (600, 441, True, False, 1040),
        (600, 500, False, True, 1040),
    ],
)
def test_carer_disregard(earnings, partner_pay, two_carers, disabled, expected):
    # £10 couple floor, £5 ordinary partner top-up, £20 combined ceiling.
    sim = family(
        {
            "iidb": 1,
            "employment_income": earnings,
            "is_entitled_to_carer_benefit": True,
            "dla_m": int(disabled),
        },
        36 if partner_pay is not None else None,
        {"employment_income": partner_pay, "is_entitled_to_carer_benefit": two_carers},
    )
    assert sim.calculate(
        "income_support_earnings_disregard", 2024
    ).item() == pytest.approx(expected, abs=0.01)


@pytest.mark.parametrize("weeks", [1, 25, 39, 40, 52, 53])
def test_flat_rate_spell(weeks):
    # More than one full year falls back to the annual calculation.
    sim = family({"maternity_allowance": weeks * 184.03})
    expected = max(52 - weeks, 0) * 90.50
    assert sim.calculate("income_support", 2024).item() == pytest.approx(
        expected, abs=0.01
    )


@pytest.mark.parametrize("earnings", [0, 1200])
def test_low_rate_spell_with_weeks(earnings):
    # £100 a week for 30 weeks is below the £133 weekly applicable amount.
    sim = family(
        {
            "dla_m": 1,
            "employment_income": earnings,
            "maternity_allowance": 3000,
            "maternity_allowance_weeks": 30,
        }
    )
    assert sim.calculate("income_support", 2024).item() == pytest.approx(
        6916 - 3000 - max(0, earnings - 1040), abs=0.01
    )
