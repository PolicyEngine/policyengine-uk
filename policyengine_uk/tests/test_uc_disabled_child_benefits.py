"""Which disability benefits bring Universal Credit's lower disabled child amount.

SI 2013/376 reg. 24(2)(a) (Northern Ireland: SR 2016/216 reg. 25(2)(a)) gives it
for a child or qualifying young person entitled to Disability Living Allowance,
Personal Independence Payment, Child Disability Payment or Adult Disability
Payment, unless the higher amount applies. In 2026-27 it is 12 x 164.79 =
1,977.48, and the higher amount 12 x 514.71 = 6,176.52.
"""

import pytest

from policyengine_uk import Simulation

LOWER, HIGHER = 1_977.48, 6_176.52
AMOUNTS = (
    "uc_individual_disabled_child_element",
    "uc_individual_severely_disabled_child_element",
)


def amounts(*children, year=2026, region="LONDON", family=None, parent=None):
    """The lower and the higher amount of a parent and each child, and the award."""
    people = {
        "parent": dict(
            age=39, is_parent=True, is_claimant_or_partner=True, **(parent or {})
        )
    }
    for i, inputs in enumerate(children):
        people[f"child{i}"] = dict(
            dict(age=8, is_parent=False, is_claimant_or_partner=False), **inputs
        )
    members = list(people)
    simulation = Simulation(
        situation={
            "people": {
                name: {k: {year: v} for k, v in inputs.items()}
                for name, inputs in people.items()
            },
            "benunits": {
                "family": {
                    "members": members,
                    **{k: {year: v} for k, v in (family or {}).items()},
                }
            },
            "households": {"home": {"members": members, "region": {year: region}}},
        }
    )
    lower, higher = (simulation.calculate(name, year) for name in AMOUNTS)
    return (
        [(float(a), float(b)) for a, b in zip(lower, higher)],
        float(simulation.calculate("universal_credit", year).sum()),
    )


SEVENTEEN = dict(
    age=17,
    is_in_non_advanced_education=True,
    age_started_or_accepted_current_education_or_training=16,
)


@pytest.mark.parametrize("region", ["LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND"])
@pytest.mark.parametrize(
    "award, expected",
    [
        (dict(), (0, 0)),
        (dict(dla_sc_category="LOWER"), (LOWER, 0)),
        (dict(dla_sc_category="MIDDLE"), (LOWER, 0)),
        (dict(dla_sc_category="HIGHER"), (0, HIGHER)),
        (dict(dla_m_category="LOWER"), (LOWER, 0)),
        (dict(dla_m_category="HIGHER"), (LOWER, 0)),
        (dict(dla_sc_category="HIGHER", dla_m_category="LOWER"), (0, HIGHER)),
        (dict(SEVENTEEN, pip_dl_category="STANDARD"), (LOWER, 0)),
        (dict(SEVENTEEN, pip_m_category="ENHANCED"), (LOWER, 0)),
        (dict(SEVENTEEN, pip_dl_category="ENHANCED"), (0, HIGHER)),
    ],
)
def test_an_award_brings_one_amount(region, award, expected):
    result, _ = amounts(award, region=region)
    assert result[0] == (0, 0)
    assert result[1] == pytest.approx(expected, abs=0.01)


@pytest.mark.parametrize("region", ["LONDON", "SCOTLAND"])
def test_the_award_rises_by_the_amount(region):
    """No other income: 12 x (424.90 + 303.94) = 8,746.08, and 1,977.48 more
    for a child on middle rate care."""
    assert amounts({}, region=region)[1] == pytest.approx(8_746.08, abs=0.01)
    _, award = amounts(dict(dla_sc_category="MIDDLE"), region=region)
    assert award == pytest.approx(10_723.56, abs=0.01)


def test_each_child_and_only_children():
    middle = dict(dla_sc_category="MIDDLE")
    result, _ = amounts(middle, {}, middle, parent=middle)
    assert [x[0] for x in result] == pytest.approx([0, LOWER, 0, LOWER], abs=0.01)


def test_armed_forces_independence_payment_is_not_on_the_list():
    """It makes a child disabled for Tax-Free Childcare (SI 2015/448 reg. 5),
    but reg. 24 does not name it."""
    paid = dict(SEVENTEEN, armed_forces_independence_payment=12_000)
    assert amounts(paid)[0][1] == (0, 0)


@pytest.mark.parametrize(
    "amount, expected",
    [
        # 20 weeks at the middle rate of care, or a few at a higher one.
        (1_534, 0),
        # 52 weeks at the middle rate, or 35 at the highest.
        (3_988.40, 0),
        # 52 weeks at both highest rates is 10,119.20.
        (10_118.19, 0),
        (10_118.21, LOWER),
        (10_119.20, LOWER),
    ],
)
def test_an_amount_without_a_category_counts_from_a_years_highest_rate(
    amount, expected
):
    """An amount for the year has no dates, so a smaller one leaves the award as
    it was. is_disabled_for_benefits counts beside it."""
    result, _ = amounts(dict(dla=amount))
    assert result[1] == pytest.approx((expected, 0), abs=0.01)
    result, _ = amounts(dict(dla=amount, is_disabled_for_benefits=True))
    assert result[1] == pytest.approx((LOWER, 0), abs=0.01)


@pytest.mark.parametrize(
    "periods, expected", [(None, LOWER), (0, LOWER), (1, 0), (3, 0), (4, LOWER)]
)
def test_the_declaration_periods_entered(periods, expected):
    """One to three Tax-Free Childcare declaration periods have no dates, so the
    family keeps the result it had. The Scottish payments count as before."""
    family = {}
    if periods is not None:
        family["tax_free_childcare_eligible_declaration_periods"] = periods
    middle = dict(dla_sc_category="MIDDLE")
    assert amounts(middle, family=family)[0][1] == pytest.approx(
        (expected, 0), abs=0.01
    )
    scottish = amounts(middle, family=family, region="SCOTLAND")
    assert scottish[0][1] == pytest.approx((LOWER, 0), abs=0.01)


@pytest.mark.parametrize(
    "year, monthly",
    [(2017, 126.11), (2020, 128.25), (2022, 132.89), (2023, 146.31), (2025, 158.76)],
)
def test_other_years(year, monthly):
    result, _ = amounts(dict(dla_m_category="LOWER"), year=year)
    assert result[1] == pytest.approx((12 * monthly, 0), abs=0.01)
