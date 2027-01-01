"""Income Support, SI 1987/1967 Schedules 2, 8 and 9, 2025–26."""

import pytest

from policyengine_uk import Simulation


def couples(cases):
    people, families, homes = {}, {}, {}
    for i, (nation, younger, older) in enumerate(cases):
        for reverse in (False, True):
            key = f"family{i}_{reverse}"
            names = [key + "a", key + "b"]
            adults = [{"age": 60, **younger}, {"age": 70, **older}]
            if reverse:
                adults.reverse()
            for name, facts in zip(names, adults):
                people[name] = {k: {2025: v} for k, v in facts.items()}
            families[key] = {
                "members": names,
                "income_support_eligible": {2025: True},
                "severe_disability_premium": {2025: 0},
            }
            homes[key] = {"members": names, "country": {2025: nation}}
    return Simulation(
        situation={"people": people, "benunits": families, "households": homes}
    )


def test_enhanced_premium_excluded():
    high = {"dla_sc_category": "HIGHER"}
    pension = {"private_pension_income": 9100}
    sim = couples(
        [
            ("ENGLAND", high | pension, pension),
            ("ENGLAND", high | {"sda_reported": 520}, {}),
            ("ENGLAND", high, {"afcs_reported": 6240}),
        ]
    )
    # Sch 2 para 6(2). (£144.65 + £201.95) × 52 less £18,200,
    # £115 × 52 or (£6,240 - £10 × 52), floored at zero.
    assert sim.calculate("income_support_entitlement", 2025).tolist() == pytest.approx(
        [0.0000] * 2 + [12043.2000] * 2 + [12303.2000] * 2, abs=0.001
    )


def test_northern_ireland_uncounted_payments():
    ni = "NORTHERN_IRELAND"
    sim = couples(
        [
            (ni, {"sda_reported": 520}, {}),
            (ni, {}, {"iidb_reported": 11715.60}),
            (ni, {}, {"afcs": 520}),
            (ni, {}, {"war_widows_pension": 520}),
            (ni, {"maternity_allowance": 520}, {}),
            (ni, {"is_blind": False, "iidb": 0}, {"afcs": 0}),
        ]
    )
    # Interim treatment: £144.65 × 52 plus £61.65 × 52 for SDA only.
    # With no payment, (£144.65 + £201.95) × 52 / 12.
    awards = sim.calculate("income_support_entitlement", 2025).tolist()
    assert awards[:10] == pytest.approx([10727.6000] * 2 + [7521.8000] * 8, abs=0.001)
    assert [v / 12 for v in awards[10:]] == pytest.approx([1501.9333] * 2, abs=0.001)


def test_unknown_incapacity_term():
    sim = couples(
        [
            ("ENGLAND", {"incapacity_benefit": 2600}, {"afcs_reported": 10400}),
            ("WALES", {"incapacity_benefit": 2600}, {"age": 61, "afcs": 10400}),
        ]
    )
    # £18,023.20 - £2,600 - (£10,400 - £520). Working-age control
    # keeps the existing unknown-term rule, £7,521.80 - £2,600.
    assert sim.calculate("income_support_entitlement", 2025).tolist() == pytest.approx(
        [5543.2000] * 2 + [4921.8000] * 2, abs=0.001
    )


def test_older_partner_earnings_disregard():
    sim = couples(
        [
            (
                "ENGLAND",
                {"employment_income": pay, "weekly_hours": 2},
                {"aa_category": "LOWER", "afcs_reported": 11024},
            )
            for pay in (519.99, 520, 520.01, 1560)
        ]
    )
    # Sch 2 para 11 and Sch 8 para 6. £18,023.20 - (£11,024 - £520)
    # less earnings above £10 × 52.
    assert sim.calculate("income_support_entitlement", 2025).tolist() == pytest.approx(
        [7519.2000] * 4 + [7519.1900] * 2 + [6479.2000] * 2, abs=0.001
    )
