"""Scottish transfers under SSI 2023/302 reg 12 and Schedule 1."""

import pytest

from policyengine_uk import Simulation


def couple(reverse=False, csp=972.40, pension=3286.40, both=False):
    people = {
        "carer": {
            "age": {2024: 71},
            "care_hours": {2024: 35},
            "state_pension": {2024: pension},
            "carer_support_payment": {2024: csp},
        },
        "partner": {"age": {2024: 71}, "private_pension_income": {2024: 19500}},
    }
    if both:
        for person in people.values():
            person.update(
                private_pension_income={2024: 12000},
                care_hours={2024: 35},
                carer_support_payment={2024: 4258.80},
            )
    if reverse:
        people = dict(reversed(people.items()))
    return Simulation(
        situation={
            "people": people,
            "benunits": {
                "b": {
                    "members": list(people),
                    "is_married": {2024: False},
                    "partners_care_for_same_severely_disabled_person": {2024: False},
                }
            },
            "households": {
                "h": {
                    "members": list(people),
                    "region": {2024: "SCOTLAND"},
                    "council_tax": {2024: 3500 if both else 2100},
                    "savings": {2024: 0},
                }
            },
        }
    )


@pytest.mark.parametrize("reverse", [False, True])
def test_dundee(reverse):
    sim = couple(reverse)
    assert sum(sim.calculate("carers_allowance", 2024)) == 0
    # Income 19500 + 3286.40 + 972.40 - 1362.94, above 397.60 x 52.
    assert sim.calculate("council_tax_benefit", 2024)[0] == pytest.approx(
        2100 - 0.2 * (22395.86 - 397.60 * 52), abs=0.001
    )


@pytest.mark.parametrize("csp", [-0.01, 0, 0.01, 972.39, 972.40, 972.41])
def test_balance(csp):
    assert couple(csp=csp).calculate("carers_allowance", 2024)[0] == pytest.approx(
        max(0, 81.90 * 52 - 3286.40 - max(0, csp)), abs=0.001
    )


@pytest.mark.parametrize("csp", [2129.40, 4258.80])
def test_split(csp):
    sim = couple(csp=csp, pension=0)
    assert sim.calculate("carers_allowance", 2024)[0] == pytest.approx(
        4258.80 - csp, abs=0.001
    )
    assert sim.calculate("council_tax_benefit", 2024)[0] == pytest.approx(
        1755.8680, abs=0.001
    )


def test_two_carers():
    sim = couple(pension=0, both=True)
    # Each pays 2306 x 19% + 1382.80 x 20%, each earns a premium.
    income = 2 * (12000 + 4258.80 - 714.70)
    applicable = (352 + 2 * 45.60) * 52
    assert sim.calculate("council_tax_benefit", 2024)[0] == pytest.approx(
        3500 - 0.2 * (income - applicable), abs=0.001
    )


@pytest.mark.parametrize(
    "year,rate", [(2022, 69.70), (2023, 76.75), (2024, 81.90), (2025, 83.30)]
)
def test_transfer_years(year, rate):
    # One week after commencement on 19 November 2023. Annual inputs
    # identify the transfer year but cannot identify its day.
    people = {
        name: {
            "age": {year: 41},
            "care_hours": {year: 40},
            "would_claim_carers_allowance": {year: True},
            "cares_for_severely_disabled_person": {year: True},
        }
        for name in ("moved", "other", "english")
    }
    for name in ("moved", "english"):
        people[name]["carer_support_payment"] = {year: rate}
    sim = Simulation(
        situation={
            "people": people,
            "benunits": {"b" + n: {"members": [n]} for n in people},
            "households": {
                "h" + n: {
                    "members": [n],
                    "region": {year: "LONDON" if n == "english" else "SCOTLAND"},
                }
                for n in people
            },
        }
    )
    weeks = 0 if year >= 2025 else 52
    transferred = int(year in (2023, 2024))
    assert sim.calculate("carers_allowance", year) == pytest.approx(
        [(weeks - transferred) * rate, weeks * rate, 52 * rate], abs=0.001
    )
    sim.set_input("carers_allowance", year, [100, 0, 50])
    assert list(sim.calculate("carers_allowance", year)) == [100, 0, 50]
