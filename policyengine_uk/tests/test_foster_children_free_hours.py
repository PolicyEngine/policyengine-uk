"""Working parent hours for children placed with foster parents in England."""

import pytest

from policyengine_uk import Simulation


def family(
    year=2026,
    income=30_000,
    partner=None,
    sibling=False,
    region="LONDON",
    agreed=True,
    born=None,
    limited_capability=False,
    carer_age=38,
    partner_agreed=False,
):
    people = {
        "carer": {"age": carer_age, "employment_income": income, "is_parent": True},
        "child": {
            "age": 3,
            "date_of_birth": (year - 3) * 10000 + 115,
            "is_looked_after_by_local_authority": True,
        },
    }
    if born is not None:
        people["child"].update(age=year - born // 10000, date_of_birth=born)
    if agreed is not None:
        people["carer"]["foster_parent_work_agreed_for_free_hours"] = agreed
    if partner is not None:
        people["partner"] = {
            "age": 35 if carer_age == 38 else 38,
            "employment_income": partner,
            "is_parent": True,
            "foster_parent_work_agreed_for_free_hours": partner_agreed,
        }
        if limited_capability:
            people["partner"]["uc_limited_capability_for_WRA"] = True
    if sibling:
        people["own"] = {"age": 3, "date_of_birth": (year - 3) * 10000 + 120}
    members = list(people)
    sim = Simulation(
        situation={
            "people": {
                name: {key: {year: value} for key, value in inputs.items()}
                for name, inputs in people.items()
            },
            "benunits": {"family": {"members": members}},
            "households": {"home": {"members": members, "region": {year: region}}},
        }
    )
    return lambda variable: sim.calculate(variable, year)


def test_foster_child_of_three_2026():
    calculate = family()
    assert not calculate("tax_free_childcare_qualifying_child")[1]
    assert calculate("universal_childcare_entitlement")[1] == pytest.approx(3767.70)
    assert calculate("extended_childcare_entitlement")[0] == pytest.approx(3767.70)
    assert calculate("extended_childcare_entitlement_total_per_child")[
        1
    ] == pytest.approx(7535.40)


@pytest.mark.parametrize("agreed", [False, None])
def test_without_confirmation(agreed):
    assert family(agreed=agreed)("extended_childcare_entitlement")[0] == 0


@pytest.mark.parametrize("year, terms", [(2017, 0), (2018, 2), (2019, 3)])
def test_first_foster_terms(year, terms):
    # 31 August 2018 commencement. The model uses the earliest rate (£5.88).
    calculate = family(year=year, income=1_000)
    assert calculate("extended_childcare_entitlement")[0] == pytest.approx(
        5.88 * 38 * 15 * terms / 3
    )
    assert calculate("extended_childcare_entitlement_total_per_child")[
        1
    ] == pytest.approx(5.88 * 38 * 30 * terms / 3)


@pytest.mark.parametrize(
    "income, partner, eligible",
    [
        (100_000, None, True),
        (100_001, None, False),
        (1_000, 30_000, True),
        (30_000, 1_000, False),
        (1_000, 100_001, False),
    ],
)
def test_income_conditions(income, partner, eligible):
    calculate = family(income=income, partner=partner)
    assert calculate("extended_childcare_entitlement")[0] == pytest.approx(
        3767.70 if eligible else 0
    )


@pytest.mark.parametrize(
    "year, income, rate, own",
    [
        (2019, 1_000, 5.88, 0),
        (2019, 30_000, 5.88, 3351.60),
        (2023, 1_000, 5.88, 3351.60),
        (2026, 1_000, 6.61, 3767.70),
        (2026, 30_000, 6.61, 3767.70),
    ],
)
def test_own_child_minimum_income(year, income, rate, own):
    calculate = family(year=year, income=income, sibling=True)
    assert calculate("extended_childcare_entitlement_per_child") == pytest.approx(
        [0, rate * 38 * 15, own]
    )


@pytest.mark.parametrize("carer_age", [35, 38])
@pytest.mark.parametrize(
    "income, partner, partner_agreed, expected",
    [
        (1_000, 30_000, False, 3767.70),
        (30_000, 1_000, False, 0),
        (1_000, 30_000, True, 3767.70),
        (30_000, 1_000, True, 3767.70),
        (1_000, 100_001, True, 0),
        (100_001, 1_000, True, 0),
    ],
)
def test_foster_couples(carer_age, income, partner, partner_agreed, expected):
    calculate = family(
        income=income,
        partner=partner,
        carer_age=carer_age,
        partner_agreed=partner_agreed,
    )
    assert calculate("extended_childcare_entitlement")[0] == pytest.approx(expected)


@pytest.mark.parametrize("region", ["SCOTLAND", "WALES"])
def test_outside_england(region):
    assert family(region=region)("extended_childcare_entitlement")[0] == 0


@pytest.mark.parametrize("born, terms", [(20150501, 2), (20140115, 0)])
def test_commencement_intersects_birthday_and_school(born, terms):
    calculate = family(year=2018, born=born)
    assert calculate("extended_childcare_entitlement")[0] == pytest.approx(
        5.88 * 38 * 15 * terms / 3
    )


def test_full_year_under_two():
    calculate = family(born=20250615, income=1_000)
    assert calculate("extended_childcare_entitlement")[0] == pytest.approx(
        12.04 * 38 * 30
    )


@pytest.mark.parametrize("year, expected", [(2019, 0), (2026, 3767.70)])
def test_partner_with_limited_capability(year, expected):
    # Reg 15(4) replaces the income condition. The earlier reg 9 only
    # deemed the partner to be in work, so the limit still applied.
    calculate = family(
        year=year, income=1_000, partner=100_001, limited_capability=True
    )
    assert calculate("extended_childcare_entitlement")[0] == pytest.approx(expected)
