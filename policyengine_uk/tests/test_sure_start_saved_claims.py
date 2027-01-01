"""Scottish claims saved by SI 2018/1138 article 4."""

import pytest

from policyengine_uk.tests.test_best_start_grant_early_years import (
    ADULT,
    ON_UC,
    simulate,
)

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
BABY = {"age": -1, "date_of_birth": 20190110}


@pytest.mark.parametrize("count", [2, 3])
@pytest.mark.parametrize("days", [0, 1, 2])
def test_saved_delivery(count, days):
    # SI 2005/3061 reg 5A(5)-(6) gives £500 for each child.
    award = count * 500.0000
    mother = {**ADULT, "ssmg_reported": award}
    sibling = {**BABY, "child_limit_multiple_birth_exception": True}
    last = {**sibling, "date_of_birth": 20190110 + days}
    children = [BABY, *([sibling] * (count - 2)), last]
    sim = simulate(2018, [([mother, *children], ON_UC)])
    assert sim.calculate("best_start_grant", 2018)[0] == 0.0000
    assert sim.calculate("ssmg", 2018)[0] == award


def test_saved_twin_pregnancy():
    mother = {**ADULT, "ssmg_reported": 1000, "best_start_pregnancy_weeks": 32}
    sim = simulate(2018, [([mother], {**ON_UC, "best_start_expected_babies": 2})])
    # Regulation 5A(5)(b) includes both expected babies.
    assert sim.calculate("ssmg", 2018)[0] == 1000.0000
    assert sim.calculate("best_start_grant", 2018)[0] == 0.0000


@pytest.mark.parametrize("pregnant", [False, True])
def test_previous_year_receipt(pregnant):
    older = {"age": 1, "date_of_birth": 20170901}
    mother = {**ADULT, "best_start_pregnancy_weeks": 24 if pregnant else 0}
    family = [mother, older] if pregnant else [mother, older, BABY]
    sim = simulate(2018, [(family, ON_UC)])
    sim.set_input("ssmg_reported", 2017, [500] + [0] * (len(family) - 1))
    # SSI 2018/370 Schedule 2 para 6, subsequent child.
    assert sim.calculate("best_start_grant", 2018)[0] == 300.0000
    assert sim.calculate("ssmg", 2018)[0] == 0.0000


def test_saved_payment_on_pensioner_taper():
    pensioner = {
        "age": 67,
        "is_claimant_or_partner": True,
        "private_pension_income": 20000,
    }
    mother = {"age": 35, "is_claimant_or_partner": True}
    credits = {"child_tax_credit": 2600, "universal_credit": 0}
    families = [
        ([pensioner, {**mother, "ssmg_reported": receipt}, BABY], credits)
        for receipt in (0, 500)
    ]
    sim = simulate(2018, families)
    sim.set_input("council_tax", 2018, [1500, 1500])
    assert sim.calculate("council_tax_reduction_pensioner", 2018).all()
    # SSI 2012/319 reg 27(1)(j)(x) disregards the whole social fund payment.
    income = sim.calculate("council_tax_reduction_applicable_income", 2018)
    reduction = sim.calculate("council_tax_reduction", 2018)
    assert 0 < reduction[0] < 1500
    assert reduction[1] - reduction[0] == 0.0000
    assert income[1] - income[0] == 0.0000


def test_whole_grants_and_positive_receipts():
    # Regulation 5A limits this single birth to one £500 grant.
    receipts = [-0.01, 0, 0.01, 499.99, 500, 500.01, 600, 999.99, 1000, 1000.01]
    families = [([{**ADULT, "ssmg_reported": r}, BABY], ON_UC) for r in receipts]
    sim = simulate(2018, families)
    assert list(sim.calculate("ssmg", 2018)[::2]) == [0.0000] * 2 + [500.0000] * 8
    assert list(sim.calculate("best_start_grant", 2018)) == (
        [600.0000] * 2 + [0.0000] * 8
    )


def test_delivery_across_month_end():
    mother = {**ADULT, "ssmg_reported": 1000}
    first = {**BABY, "date_of_birth": 20190131}
    families = [
        (
            [
                mother,
                first,
                {
                    **BABY,
                    "date_of_birth": date,
                    "child_limit_multiple_birth_exception": flagged,
                },
            ],
            ON_UC,
        )
        for date, flagged in [(20190202, True), (20190203, True), (20190201, False)]
    ]
    # Schedule 2 para 1(b) excludes both marked twins covered by Sure Start.
    # The unmarked later child still receives the £300 subsequent rate.
    sim = simulate(2018, families)
    assert list(sim.calculate("best_start_grant", 2018)) == [0.0000, 0.0000, 300.0000]


def test_twins_without_a_saved_receipt():
    # Five deliveries, with and without an older sibling. Schedule 2 para 6
    # pays £300 per baby plus £300 for multiples and £300 for a first child.
    families = []
    for date in (20181210, 20181211, 20190110, 20190201, 20190320):
        first = {**BABY, "date_of_birth": date}
        second = {**first, "child_limit_multiple_birth_exception": True}
        for older in ([], [{"age": 8}]):
            families.append(([ADULT, first, second, *older], ON_UC))
    sim = simulate(2018, families)
    assert list(sim.calculate("best_start_grant", 2018)) == [1200.0000, 900.0000] * 5
    assert not sim.calculate("ssmg", 2018).any()


def test_saved_claim_across_start_date():
    # Article 4 saves the earlier claim regardless of the delivery date.
    mother = {**ADULT, "ssmg_reported": 500}
    families = [
        ([mother, {**BABY, "date_of_birth": date}], ON_UC)
        for date in (20181209, 20181210, 20181211)
    ]
    sim = simulate(2018, families)
    assert list(sim.calculate("ssmg", 2018)[::2]) == [500.0000] * 3
    assert not sim.calculate("best_start_grant", 2018).any()


@pytest.mark.parametrize(
    "dates",
    [
        (20190110, 20190110, 20190113),
        (20190110, 20190113),
        (20181205, 20181208),
        (20180610, 20181027),  # 139 days
        (20180610, 20181028),  # 140 days
    ],
)
def test_delayed_multiple_birth(dates):
    # Reg 5A(5)-(6) counts children of the same pregnancy, even days apart.
    award = len(dates) * 500.0000
    mother = {**ADULT, "ssmg_reported": award}
    children = [
        {
            "age": 0 if date <= 20181006 else -1,
            "date_of_birth": date,
            "child_limit_multiple_birth_exception": i > 0,
        }
        for i, date in enumerate(dates)
    ]
    sim = simulate(2018, [([mother, *children], ON_UC)])
    assert sim.calculate("ssmg", 2018)[0] == award
    assert sim.calculate("best_start_grant", 2018)[0] == 0.0000


def test_later_twins_after_saved_single_birth():
    mother = {**ADULT, "ssmg_reported": 500}
    first = {"age": 0, "date_of_birth": 20180410}
    twin = {**BABY, "date_of_birth": 20190320}
    second = {**twin, "child_limit_multiple_birth_exception": True}
    sim = simulate(2018, [([mother, first, twin, second], ON_UC)])
    # Schedule 2 para 6 pays two subsequent rates plus one supplement.
    assert sim.calculate("ssmg", 2018)[0] == 500.0000
    assert sim.calculate("best_start_grant", 2018)[0] == 900.0000


@pytest.mark.parametrize("rate", [0.0000, 100.0000, 250.0000, 500.0000])
def test_saved_grant_at_reformed_rate(rate):
    mother = {**ADULT, "ssmg_reported": 500}
    baby = {"age": 0, "date_of_birth": 20180801}
    twin = {**baby, "child_limit_multiple_birth_exception": True}
    # Regulation 5: £500 records one grant even if there are two babies.
    families = [([mother, baby], ON_UC), ([mother, baby, twin], ON_UC)]
    reform = {"gov.dwp.ssmg.rate": {"2018": rate}}
    sim = simulate(2018, families, reform=reform)
    assert list(sim.calculate("ssmg", 2018)[[0, 2]]) == [rate, rate]
    assert not sim.calculate("best_start_grant", 2018).any()


def test_receipt_limited_to_babies_born_or_expected():
    mother = {**ADULT, "ssmg_reported": 26000}
    twin = {**BABY, "child_limit_multiple_birth_exception": True}
    pregnant = {**mother, "best_start_pregnancy_weeks": 32}
    families = [
        ([mother, BABY], ON_UC),
        ([pregnant], {**ON_UC, "best_start_expected_babies": 2}),
        *[
            ([{**ADULT, "ssmg_reported": r}, BABY, twin], ON_UC)
            for r in (999.99, 1000, 1000.01, 26000)
        ],
    ]
    # Regulation 5A: at most one grant per baby, even for 52 x £500.
    sim = simulate(2018, families)
    assert list(sim.calculate("ssmg", 2018, map_to="benunit")) == [
        500.0000,
        1000.0000,
        500.0000,
        1000.0000,
        1000.0000,
        1000.0000,
    ]


def test_marked_birth_after_delivery_window():
    mother = {**ADULT, "ssmg_reported": 500}
    first = {"age": 0, "date_of_birth": 20180610}
    later = {
        **BABY,
        "date_of_birth": 20181029,  # 141 days later
        "child_limit_multiple_birth_exception": True,
    }
    sim = simulate(2018, [([mother, first, later], ON_UC)])
    # Outside the inferred delivery, £300 plus the £300 supplement.
    assert sim.calculate("best_start_grant", 2018)[0] == 600.0000
