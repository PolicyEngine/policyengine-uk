"""Pension Credit's carer addition at the rate in force each year.

State Pension Credit Regulations 2002 (SI 2002/1792) reg. 6(8), as in force on
15 April of each year. Each partner who cares gets one addition. The amounts
are the weekly rates in the regulation times 52.
"""

import pytest

from policyengine_uk import Simulation

RATES = {
    2015: 34.60,
    2016: 34.60,
    2017: 34.95,
    2018: 36.00,
    2019: 36.85,
    2020: 37.50,
    2021: 37.70,
    2022: 38.85,
    2023: 42.75,
    2024: 45.60,
    2025: 46.40,
    2026: 48.15,
}
NATIONS = ["ENGLAND", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]


def simulate(year, homes, **options):
    """Each home is (nation, [families]); each family is a list of people."""
    situation = {"people": {}, "benunits": {}, "households": {}}
    for h, (nation, families) in enumerate(homes):
        members = []
        for f, family in enumerate(families):
            names = [f"p{h}_{f}_{i}" for i in range(len(family))]
            for name, person in zip(names, family):
                situation["people"][name] = {
                    variable: {year: value} for variable, value in person.items()
                }
            situation["benunits"][f"b{h}_{f}"] = {"members": names}
            members += names
        situation["households"][f"h{h}"] = {
            "members": members,
            "country": {year: nation},
        }
    return Simulation(situation=situation, **options)


def pensioner(pension=5_200, hours=0, **inputs):
    return {
        "age": 75,
        "state_pension_reported": pension,
        "care_hours": hours,
        **inputs,
    }


@pytest.mark.parametrize("year", list(RATES))
def test_carer_addition_by_nation_and_couple(year):
    homes = [(nation, [[pensioner(hours=40)]]) for nation in NATIONS]
    homes += [
        # Exactly 35 hours is enough and a little less is not.
        ("ENGLAND", [[pensioner(hours=35)]]),
        ("ENGLAND", [[pensioner(hours=34.9)]]),
        ("ENGLAND", [[pensioner(hours=0)]]),
        ("ENGLAND", [[pensioner(hours=40), pensioner()]]),
    ]
    simulation = simulate(year, homes)
    one = RATES[year] * 52
    assert simulation.calculate(
        "carer_minimum_guarantee_addition", year
    ).tolist() == pytest.approx([one, one, one, one, one, 0, 0, one], abs=0.01)


def test_single_carer_in_2015_by_hand():
    simulation = simulate(2015, [("ENGLAND", [[pensioner(hours=40)]])])
    # Guarantee £151.20 and carer addition £34.60 a week. Income is the
    # State Pension of £100 a week: Carer's Allowance of £62.10 is less than
    # the pension, so none is paid.
    assert simulation.calculate("minimum_guarantee", 2015)[0] == pytest.approx(
        (151.20 + 34.60) * 52, abs=0.01
    )
    assert simulation.calculate("guarantee_credit", 2015)[0] == pytest.approx(
        (151.20 + 34.60 - 100) * 52, abs=0.01
    )


def test_exact_limit_of_the_guarantee_in_2017():
    # Income of exactly £159.35 + £34.95 a week leaves nothing to top up.
    limit = (159.35 + 34.95) * 52
    homes = [
        ("ENGLAND", [[pensioner(pension=pension, hours=40)]])
        for pension in (limit - 52, limit)
    ]
    guarantee = simulate(2017, homes).calculate("guarantee_credit", 2017)
    assert guarantee.tolist() == pytest.approx([52, 0], abs=0.01)


def test_second_family_and_losses_do_not_move_the_addition():
    carer = pensioner(hours=40, self_employment_income=-3_000)
    lodger = {"age": 40, "employment_income": 9_000}
    simulation = simulate(2016, [("WALES", [[carer], [lodger]])])
    assert simulation.calculate(
        "carer_minimum_guarantee_addition", 2016
    ).tolist() == pytest.approx([34.60 * 52, 0], abs=0.01)
    assert simulation.calculate("pension_credit", 2016)[1] == 0


def test_a_reform_of_the_rate_still_applies():
    reform = {"gov.dwp.pension_credit.guarantee_credit.carer.addition": {"2016": 50}}
    simulation = simulate(2016, [("ENGLAND", [[pensioner(hours=40)]])], reform=reform)
    assert simulation.calculate("carer_minimum_guarantee_addition", 2016)[
        0
    ] == pytest.approx(50 * 52, abs=0.01)
