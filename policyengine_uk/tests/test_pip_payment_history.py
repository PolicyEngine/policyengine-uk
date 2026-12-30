"""Continuing mobility awards under SI 2013/377 reg 27 and SSI 2022/54 reg 25."""

import pytest

from policyengine_uk import Simulation


@pytest.mark.parametrize(
    "payment, amount, expected",
    [
        ("pip_m", 4006.60, 4160),
        ("adp_mobility", 4006.60, 4160),
        ("pip", 7849.40, 4160),  # 52 × (73.90 + 77.05)
        ("pip_m", 1518.40, 1575.60),  # 52 × 29.20 becomes 52 × 30.30
        ("pip_m", 1518.39, 0),
        ("pip_m", 1518.41, 0),
        ("pip_m", 4006.59, 0),
        ("pip_m", 4006.61, 0),
        ("pip", 3842.80, 0),
    ],
)
@pytest.mark.parametrize("reverse", [False, True])
def test_prior_payment(payment, amount, expected, reverse):
    facts = {"age": {2026: 70}, "pip_m_points": {2026: 12}}
    daily = {"pip_dl_category": {2025: "STANDARD"}}
    people = {
        "paid": facts | daily | {payment: {2025: amount}},
        "daily": facts | daily,
        "unknown": facts,
        "younger": facts | daily | {"age": {2026: 40}},
        "override": facts
        | daily
        | {payment: {2025: amount}, "pip_m_category": {2025: "STANDARD"}},
    }
    country = "SCOTLAND" if payment == "adp_mobility" else "ENGLAND"
    if reverse:
        people = dict(reversed(people.items()))
    sim = Simulation(
        situation={
            "people": people,
            "households": {
                "one": {"members": ["paid", "daily"], "country": {2026: country}},
                "two": {
                    "members": ["unknown", "younger", "override"],
                    "country": {2026: country},
                },
            },
        }
    )
    variable = "adp_mobility" if country == "SCOTLAND" else "pip_m"
    amounts = [expected, 0, 4160, 4160, 1575.60]
    assert sim.calculate(variable, 2026).tolist() == pytest.approx(
        amounts[::-1] if reverse else amounts, abs=0.01
    )


def test_payment_link_ends_after_one_year():
    sim = Simulation(
        situation={
            "people": {
                str(end): {
                    "age": {2026: 70},
                    "pip_m": {2023: 3692},  # £71 × 52
                    "pip_dl_category": {2023: "STANDARD"},
                    "pip_m_points": {end: 0, 2026: 12},
                }
                for end in (2024, 2025)
            }
        }
    )
    assert sim.calculate("pip_m", 2026).tolist() == pytest.approx([0, 4160], abs=0.01)
