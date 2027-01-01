"""The low earner's pension payment (FA 2004 s. 193A), from 2024-25.

HMRC pays someone in a net pay pension scheme the basic rate on their
contributions less the income tax the contributions saved. The amounts in the
examples are worked out by hand.
"""

import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.utils.household_subset import SHARED_CALCULATIONS

PAYMENT = "low_earners_pension_payment"
CONTRIBUTIONS = "employee_pension_contributions"
IN_EFFECT = "gov.hmrc.pensions.low_earners_pension_payment.in_effect"


def simulate(year, people, region="LONDON", benunits=None, households=None, **options):
    names = [f"person_{i}" for i in range(len(people))]
    benunits = benunits or [[name] for name in names]
    households = households or [names]
    return Simulation(
        situation={
            "people": {
                name: {
                    "age": {year: 40},
                    **{key: {year: value} for key, value in person.items()},
                }
                for name, person in zip(names, people)
            },
            "benunits": {
                f"benunit_{i}": {"members": members}
                for i, members in enumerate(benunits)
            },
            "households": {
                f"household_{i}": {"members": members, "region": {year: region}}
                for i, members in enumerate(households)
            },
        },
        **options,
    )


def worker(wages, contributions=600, **others):
    return {"employment_income": wages, CONTRIBUTIONS: contributions, **others}


@pytest.mark.parametrize("region", ["LONDON", "WALES", "NORTHERN_IRELAND"])
def test_the_payment_outside_scotland(region):
    people = [
        # No tax with or without the £600: 20% of £600.
        worker(12_000),
        # £430 of the £600 saved tax, £86: £120 - £86.
        worker(13_000),
        # All of it saved 20%.
        worker(13_170),
        worker(30_000),
        worker(60_000),
        # At the allowance, and nothing paid in or less than nothing.
        worker(12_570),
        worker(12_000, 0),
        worker(12_000, -600),
        # The relief frees allowance for dividends taxed at 8.75%:
        # £120 - £52.50.
        worker(12_570, dividend_income=20_000),
        # No relief from age 75.
        worker(12_000, age=75),
        # Relief at source already gives the basic rate.
        {"employment_income": 12_000, "personal_pension_contributions": 600},
    ]
    payment = simulate(2025, people, region).calculate(PAYMENT, 2025)
    np.testing.assert_allclose(
        payment, [120, 34, 0, 0, 0, 120, 0, 0, 67.5, 0, 0], atol=0.02
    )


def test_the_payment_in_scotland():
    people = [
        worker(12_000),
        # £430 at the 19% starter rate, £81.70: £120 - £81.70.
        worker(13_000),
        # All £600 at 19%: the last 1%.
        worker(14_000),
        # Taxable income of £3,430 falls to £2,830, just above the £2,827
        # starter band: all at 20%.
        worker(16_000),
        # £3 of the £600 at 20% less, so £597 at 20% and £3 at 19%.
        worker(15_994),
        worker(40_000),
    ]
    payment = simulate(2025, people, "SCOTLAND").calculate(PAYMENT, 2025)
    np.testing.assert_allclose(payment, [120, 38.3, 6, 0, 0.03, 0], atol=0.011)


@pytest.mark.parametrize("year, expected", [(2015, 0), (2023, 0), (2024, 120)])
def test_it_starts_in_2024_25(year, expected):
    payment = simulate(year, [worker(9_000)]).calculate(PAYMENT, year)
    np.testing.assert_allclose(payment, [expected], atol=0.01)


def test_it_reaches_income_and_spending_but_no_tax_or_benefit():
    # A couple with a child, and a second family in the same home.
    people = [
        worker(12_000),
        worker(0, 0),
        {"age": 5},
        worker(11_000, 1_000),
    ]
    layout = dict(
        benunits=[["person_0", "person_1", "person_2"], ["person_3"]],
        households=[[f"person_{i}" for i in range(4)]],
    )
    law = simulate(2025, people, **layout)
    without = simulate(2025, people, reform={IN_EFFECT: {"2025": False}}, **layout)
    np.testing.assert_allclose(
        law.calculate(PAYMENT, 2025), [120, 0, 0, 200], atol=0.01
    )
    for variable in ("household_net_income", "household_benefits", "gov_spending"):
        rise = law.calculate(variable, 2025) - without.calculate(variable, 2025)
        np.testing.assert_allclose(rise, [320], atol=0.02, err_msg=variable)
    for variable in ("income_tax", "national_insurance", "universal_credit"):
        np.testing.assert_array_equal(
            law.calculate(variable, 2025), without.calculate(variable, 2025)
        )


def test_a_marriage_allowance_recipient_who_owes_no_tax_is_paid():
    # The Marriage Allowance (£252) covers the tax on £13,800 less £12,570,
    # £246, with or without the £600. It is in ITA 2007 Part 3 Chapter 3A,
    # which s. 193A(2)(b) does not name, so the £600 saved nothing.
    people = [worker(9_000), worker(13_800)]
    simulation = simulate(2025, people, benunits=[["person_0", "person_1"]])
    np.testing.assert_allclose(
        simulation.calculate(PAYMENT, 2025), [120, 120], atol=0.02
    )


@pytest.mark.parametrize(
    "region, expected",
    [
        ("LONDON", [514, 514, 514, 0]),
        # Step 3 does not name the Scottish and Welsh rules, and the basic
        # rate alone is less than net pay saved.
        ("WALES", [0, 0, 514, 0]),
    ],
)
def test_large_contributions_by_a_higher_rate_taxpayer(region, expected):
    people = [
        # Net pay saves £11,432, all the tax. Relief at source would give
        # £10,000 and £9,730 x 20% from the higher limit: £11,946.
        worker(60_000, 50_000),
        # £9,432 against £9,000 + £4,730 x 20% = £9,946.
        worker(55_000, 45_000),
        # Never at the higher rate: £30,000 x 20% - £5,486.
        worker(40_000, 30_000),
        # Income stays over the allowance: the two are equal.
        worker(60_000, 40_000),
    ]
    payment = simulate(2026, people, region).calculate(PAYMENT, 2026)
    np.testing.assert_allclose(payment, expected, atol=0.05)


def test_charges_and_reductions_count_in_the_tax_saved():
    people = [
        # Taxed on £52,430, £13,432, and nothing with the contributions.
        # Relief at source: £12,000 + £14,730 x 20% = £14,946, less £13,432
        # and, with two children, the Child Benefit charge also saved.
        worker(65_000, 60_000),
        {"age": 5},
        {"age": 3},
        # A reduction of £11,000 leaves £432 of the £11,432 to save. Step 3
        # saves no more than that: £2,000 + £432 - £432.
        worker(60_000, 10_000, other_tax_credits=11_000),
    ]
    simulation = simulate(
        2025, people, benunits=[["person_0", "person_1", "person_2"], ["person_3"]]
    )
    nothing_paid = simulate(
        2025,
        [{**people[0], CONTRIBUTIONS: 0}, *people[1:]],
        benunits=[["person_0", "person_1", "person_2"], ["person_3"]],
    )
    charge = nothing_paid.calculate("CB_HITC", 2025)[0]
    assert 500 < charge < 600
    np.testing.assert_allclose(
        simulation.calculate(PAYMENT, 2025), [1_514 - charge, 0, 0, 2_000], atol=0.05
    )


def test_the_charges_use_the_benefits_the_family_receives():
    # The relief changes income, not awards. This pensioner couple get
    # Pension Credit, so no winter fuel charge would arise without it:
    # £5,600 - £4,686.
    pensioners = [
        worker(36_000, 28_000, age=70),
        {"age": 70},
        {"age": 5},
        {"age": 8},
    ]
    simulation = simulate(
        2025, pensioners, benunits=[[f"person_{i}" for i in range(4)]]
    )
    assert simulation.calculate("pension_credit", 2025)[0] > 0
    np.testing.assert_allclose(
        simulation.calculate(PAYMENT, 2025), [914, 0, 0, 0], atol=0.05
    )


def test_relief_at_source_still_counts_for_the_limits_and_the_taper():
    people = [
        # £39,430 within a limit of £40,700, all at 20%: £7,886 saved, and
        # £48,000 x 20% = £9,600 at source. The couple make no Marriage
        # Allowance election, since the contributions leave no tax to reduce.
        worker(9_000, 0),
        worker(52_000, 48_000, personal_pension_contributions=3_000),
        # £10,000 at source brings adjusted net income to £100,000, so the
        # allowance is whole. £97,430 with the limit at £47,700 bears £29,432.
        # £50,000 excess. With net pay no higher rate applies, so no
        # s. 192(4) extension: £37,700 x 20% + £12,300 x 40% = £12,460.
        # Without: £29,432 + £20,614.50 = £50,046.50, saving £37,586.50.
        # With £110,000 extension: £19,486 + £10,000 = £29,486.
        # Step 1 + Step 3 = £20,000 + £20,560.50 = £40,560.50.
        # £40,560.50 - £37,586.50 = £2,974.
        worker(110_000, 100_000, personal_pension_contributions=10_000),
    ]
    simulation = simulate(
        2025, people, benunits=[["person_0", "person_1"], ["person_2"]]
    )
    np.testing.assert_allclose(
        simulation.calculate(PAYMENT, 2025), [0, 1_714, 2_974], atol=0.05
    )


def test_two_contributors_in_a_couple_are_measured_one_at_a_time():
    # Each partner's payment is what it would be if the other's
    # contributions were simply part of the facts: £120 and £34.
    people = [worker(12_000), worker(13_000)]
    together = simulate(2025, people, benunits=[["person_0", "person_1"]])
    np.testing.assert_allclose(together.calculate(PAYMENT, 2025), [120, 34], atol=0.02)


def test_relief_at_source_does_not_use_up_net_pay_relief():
    # Relief at source is no deduction from income in law. Wages less the
    # £600 stay over £12,570, so net pay saved the full 20%; with wages of
    # £13,000 it saved 20% of £430.
    people = [
        worker(16_000, personal_pension_contributions=3_600),
        worker(13_500, personal_pension_contributions=800),
        worker(13_000, personal_pension_contributions=800),
        worker(12_000, personal_pension_contributions=800),
    ]
    payment = simulate(2025, people).calculate(PAYMENT, 2025)
    np.testing.assert_allclose(payment, [0, 0, 34, 120], atol=0.02)


def test_an_election_the_relief_makes_possible_is_not_kept_without_it():
    """A higher rate taxpayer can't give up allowance (ITA 2007 s. 55C(1)(c)).
    The spouse on £30,000 receives the allowance only because of the relief."""
    contributors = [
        # £11,946 with Step 3, less £11,432 saved.
        worker(60_000, 50_000),
        # £45,000 x 20% less £37,700 x 20%.
        worker(50_270, 45_000),
        # £10,054 is less than the £13,404.62 of tax on wages and dividends.
        worker(50_270, 50_270, dividend_income=20_000),
        # Able to elect with or without the relief: £120 - £120 for wages of
        # £13,000, whose cut allowance of £11,310 leaves all £600 saving 20%.
        worker(13_000),
        worker(11_000),
        # Still taxed after the relief: £12,000 leaves £138 of tax with the cut
        # allowance. £38,270 x 20% = £7,654, less £7,540 - £138.
        worker(50_270, 38_270),
    ]
    people = [p for one in contributors for p in (one, worker(30_000, 0))]
    couples = [[f"person_{i}", f"person_{i + 1}"] for i in range(0, 12, 2)]
    simulation = simulate(2025, people, benunits=couples, households=couples)
    elects = simulation.calculate("makes_marriage_allowance_election", 2025)
    payment = simulation.calculate(PAYMENT, 2025)
    assert elects[:6:2].all()
    np.testing.assert_allclose(payment[::2], [514, 1_460, 0, 0, 120, 252], atol=0.02)
    np.testing.assert_allclose(payment[1::2], 0)


@pytest.mark.parametrize(
    "personal, interest, expected",
    [
        # Setting £10 of allowance against interest leaves £37,700 of wages
        # taxed. A penny more exceeds the limit and extends it (ITA 2007
        # s. 25(2), FA 2004 s. 192(4)), so they can elect without the relief
        # too. The law gives £142: £7,760 - £7,618. The model doesn't make that
        # choice in the tax without relief, so it pays nothing.
        (13_000, 1_400, 0),
        # £7,760 - £7,538: they can elect either way.
        (13_000, 0, 222),
        # No extension, so a higher rate on interest and no election without the
        # relief: £7,760 - £7,466.
        (0, 1_400, 294),
    ],
)
def test_an_election_that_allowance_on_savings_makes_possible(
    personal, interest, expected
):
    contributor = worker(
        49_000,
        38_800,
        personal_pension_contributions=personal,
        savings_interest_income=interest,
    )
    couple = [["person_0", "person_1"]]
    simulation = simulate(2025, [contributor, worker(30_000, 0)], benunits=couple)
    assert simulation.calculate(PAYMENT, 2025) == pytest.approx([expected, 0], abs=0.02)


def test_a_marriage_allowance_the_contributions_bring_counts_as_tax_saved():
    # s. 193A(2)(a). The £2,000 takes the second spouse out of the dividend
    # upper rate, so they gain a £252 reduction on top of the tax saved on
    # dividends. That is more than £2,000 x 20%.
    people = [worker(5_000, 0), worker(12_570, 2_000, dividend_income=37_800)]
    simulation = simulate(2025, people, benunits=[["person_0", "person_1"]])
    np.testing.assert_allclose(simulation.calculate(PAYMENT, 2025), [0, 0], atol=0.02)


@pytest.mark.parametrize(
    "year, region",
    [(2024, "LONDON"), (2025, "SCOTLAND"), (2026, "WALES"), (2029, "SCOTLAND")],
)
def test_net_pay_and_payment_match_relief_at_source(year, region):
    """For drawn single people, tax saved plus the payment is the greater of
    the tax saved and the basic rate, measured with a second simulation in
    which nobody pays in."""
    rng = np.random.default_rng(year)
    people = []
    for _ in range(120):
        wages = int(rng.choice([rng.integers(0, 20_000), rng.integers(0, 150_000)]))
        people.append(
            worker(
                wages,
                int(rng.integers(0, max(1, min(wages, 8_000)))),
                dividend_income=int(rng.choice([0, 0, 300, 9_000, 60_000])),
                savings_interest_income=int(rng.choice([0, 0, 700, 7_000])),
                property_income=int(rng.choice([0, 0, 0, 9_000])),
            )
        )
    layout = dict(households=[[f"person_{i}"] for i in range(len(people))])
    simulation = simulate(year, people, region, **layout)
    stopped = [{**person, CONTRIBUTIONS: 0} for person in people]
    counterfactual = simulate(year, stopped, region, **layout)
    paid_in = np.array([person[CONTRIBUTIONS] for person in people])
    saved = np.array(
        counterfactual.calculate("income_tax_pre_charges", year), dtype=float
    ) - simulation.calculate("income_tax_pre_charges", year)
    expected = np.maximum(0, 0.2 * paid_in - saved)
    payment = simulation.calculate(PAYMENT, year)
    assert (payment > 0).sum() > 10
    np.testing.assert_allclose(payment, expected, atol=0.06)


def test_other_households_do_not_change_a_payment():
    # The second calculation of tax holds only some households.
    people = [worker(12_000), worker(30_000), worker(13_000)]
    apart = simulate(2025, people, households=[[f"person_{i}"] for i in range(3)])
    np.testing.assert_allclose(apart.calculate(PAYMENT, 2025), [120, 0, 34], atol=0.02)


@pytest.mark.parametrize("mixed", [False, True])
def test_supplied_income_is_local(mixed):
    people = [
        worker(72_570, 60_000, adjusted_net_income=12_570),
        worker(60_000, 50_000, adjusted_net_income=10_000),
        worker(13_000, adjusted_net_income=12_400),
    ]
    if mixed:
        people.append(worker(12_000, personal_pension_contributions=500))
    homes = [[f"person_{i}"] for i in range(len(people))]
    sim = simulate(2025, people, households=homes)
    np.testing.assert_allclose(
        sim.calculate(PAYMENT, 2025)[:3], [0, 514, 34], atol=0.01
    )


@pytest.mark.parametrize("mixed", [False, True])
def test_supplied_relief_is_local(mixed):
    people = [
        dict(
            employment_income=12_000,
            net_pay_pension_relief=600,
            pension_contributions_relief=600,
        )
    ]
    if mixed:
        people.append(
            worker(12_000, net_pay_pension_relief=600, pension_contributions_relief=600)
        )
    homes = [[f"person_{i}"] for i in range(len(people))]
    assert simulate(2025, people, households=homes).calculate(PAYMENT, 2025)[0] == 120


def test_charge_on_the_same_pension_input_across_the_rate_limit():
    # At £50,270, £20,000 excess costs £4,000 more without relief.
    # £10,000 excess costs £2,000 more. One pound above the limit
    # Step 3 recovers the extra charge as well as the higher-rate tax.
    people = [
        worker(wages, wages, employer_pension_contributions=total - wages)
        for wages, total in [
            (50_269, 80_000),
            (50_270, 80_000),
            (50_270, 70_000),
            (50_271, 80_000),
        ]
    ]
    np.testing.assert_allclose(
        simulate(2025, people).calculate(PAYMENT, 2025), [0, 0, 514, 2_514], atol=0.01
    )


@pytest.mark.parametrize("children,expected", [(1, 1176), (4, 503)])
def test_child_cannot_displace_parent_for_charge(children, expected):
    # 25% of £1,354 or £4,045 rounded down costs £338 or £1,011.
    people = [worker(65_000, 60_000), {"age": 12, "dividend_income": 80_000}] + [
        {"age": 5}
    ] * (children - 1)
    family = [[f"person_{i}" for i in range(len(people))]]
    assert (
        simulate(2025, people, benunits=family).calculate(PAYMENT, 2025)[0] == expected
    )


def test_only_community_investment_is_excluded_from_other_credits():
    # £1,486 falls to £486. Excluding £1,486, £986 or £0 of the
    # credit leaves £1,000, £986 or £0 saved respectively.
    people = [
        worker(
            20_000, 5_000, other_tax_credits=1486, community_investment_tax_relief=part
        )
        for part in (1486, 986, 0)
    ]
    np.testing.assert_allclose(
        simulate(2025, people).calculate(PAYMENT, 2025), [0, 14, 1000], atol=0.01
    )


def test_supplied_net_pay_and_winter_fuel_threshold():
    # Income after relief £10,000 gives £514 before recovery of £200.
    people = [
        worker(
            w,
            w - 10_000,
            age=70,
            net_pay_pension_relief=w - 10_000,
            pension_contributions_relief=w - 10_000,
            winter_fuel_payment=200,
        )
        for w in (35_000, 35_001)
    ]
    homes = [["person_0"], ["person_1"]]
    np.testing.assert_allclose(
        simulate(2025, people, households=homes).calculate(PAYMENT, 2025),
        [514, 314],
        atol=0.01,
    )


def test_step_three_restores_the_personal_allowance():
    # With enough carry-forward to avoid a charge and no tax after net pay,
    # Step 3 saves 20% of wages above £50,270. Tax without relief is
    # £33,432, £36,432 or £39,432 after tapering. The shortfalls are
    # £21,000 + £11,946 - £33,432 (nil), £22,000 + £11,946 - £33,432
    # (£514), £23,000 + £12,946 - £36,432 (nil) and
    # £24,000 + £13,946 - £39,432 (nil).
    people = [
        worker(pay, paid, unused_pension_annual_allowance=60_000)
        for pay, paid in [
            (110_000, 105_000),
            (110_000, 110_000),
            (115_000, 115_000),
            (120_000, 120_000),
        ]
    ]
    # Dividends: £500 at nil. Without relief £12,432 + £15,018.75,
    # with net pay £31,930 x 8.75%. Restoring £2,500 of allowance gives
    # Step 3 £11,432 + £15,018.75 - (£9,486 + £3,893.75) = £13,071.
    # £12,000 + £13,071 - £27,450.75 + £2,793.875 = £414.125.
    people.append(worker(60_000, 60_000, dividend_income=45_000))
    np.testing.assert_allclose(
        simulate(2025, people).calculate(PAYMENT, 2025),
        [0, 514, 0, 0, 414.12],
        atol=0.005,
    )


def test_step_three_with_child_benefit_and_pension_excess():
    # £51,974 excess. With full pay contributed the basic-rate shortfall
    # is £2,514 plus 20% of the excess above £37,700, less 20% above
    # £50,270 after extending the band. Restoring £5,987 of allowance
    # moves the top of the charge at 45%. Both children cost £2,251.
    # £2,514 + £2,854.80 - £340.80 - £2,694.15 - £2,251 = £82.85.
    people = [worker(111_974, 111_974), {"age": 5}, {"age": 3}]
    family = [["person_0", "person_1", "person_2"]]
    payment = simulate(2025, people, "NORTHERN_IRELAND", family).calculate(
        PAYMENT, 2025
    )
    assert payment[0] == pytest.approx(82.85, abs=0.005)


def test_step_three_at_both_ends_of_the_allowance_taper():
    # No pension excess. £1,000 saves at least £400 against £200 plus
    # £200 of band extension in each case (the last pound above £125,140
    # saves another 5p under net pay). Full pay gives £2,514 less 40%
    # of the lost allowance and 5% of any additional-rate slice.
    # Lost allowance: £0, £0, £0 (whole pounds), £12,570, £12,570.
    # Thus £2,514 three times, then max(0, £2,514 - £5,028) and
    # max(0, £2,514 - £5,028 - £0.05).
    people = [
        worker(pay, paid, unused_pension_annual_allowance=70_000)
        for pay in (99_999, 100_000, 100_001, 125_140, 125_141)
        for paid in (1_000, pay)
    ]
    np.testing.assert_allclose(
        simulate(2025, people).calculate(PAYMENT, 2025),
        [0, 2514, 0, 2514, 0, 2514, 0, 0, 0, 0],
        atol=0.005,
    )


@pytest.mark.parametrize(
    "region, wages, paid, expected",
    [
        ("WALES", 60_000, 50_000, 0),
        ("LONDON", 50_270, 37_700, 0),
        ("LONDON", 13_170, 600, 0),
        ("LONDON", 13_000, 600, 34),
    ],
)
@pytest.mark.parametrize("other_entry", [False, True])
def test_another_households_adjusted_income(region, wages, paid, expected, other_entry):
    # Only the last worker has a shortfall (£120 less £86), whether or not
    # another household enters its income.
    other = {"adjusted_net_income": 20_000} if other_entry else {}
    sim = simulate(
        2025,
        [worker(wages, paid), worker(20_000, 0, **other)],
        region,
        households=[["person_0"], ["person_1"]],
    )
    assert sim.calculate(PAYMENT, 2025)[0] == pytest.approx(expected, abs=0.01)


@pytest.mark.parametrize("reload_inputs", [False, True])
def test_complete_adjusted_income_inputs(reload_inputs):
    # £430 taxed at 20% before relief. Full pay contributed saves no tax.
    sim = simulate(
        2025,
        [
            worker(13_000, adjusted_net_income=12_400),
            worker(600, 600, adjusted_net_income=0),
            worker(20_000, 0, adjusted_net_income=20_000),
        ],
        households=[["person_0"], ["person_1"], ["person_2"]],
    )
    if reload_inputs:
        frame = sim.to_input_dataframe()
        frame["person_id__2025"] = [1, 2, 3]
        frame.attrs["policyengine_uk.data_year"] = 2025
        sim = Simulation(dataset=frame)
    assert list(sim.calculate(PAYMENT, 2025)) == pytest.approx([34, 120, 0], abs=0.01)


def test_explicit_zero_indistinguishable_from_missing_income():
    # The engine stores the same zero for an omitted entry (#3350).
    sim = simulate(
        2025,
        [
            worker(12_000, adjusted_net_income=0),
            worker(20_000, 0, adjusted_net_income=20_000),
        ],
        households=[["person_0"], ["person_1"]],
    )
    assert sim.calculate(PAYMENT, 2025)[0] == pytest.approx(0, abs=0.01)


@pytest.mark.parametrize(
    "pay, paid, personal, other",
    [
        (51_270, 1_000, 2_000, {"savings_interest_income": 4_000}),
        (51_270, 1_000, 2_000, {"dividend_income": 4_000}),
        (52_000, 2_600, 2_400, {"savings_interest_income": 3_000}),
        (97_378, 57_836, 18_375, {"savings_interest_income": 17_501}),
    ],
)
def test_allowance_allocation_keeps_personal_pension_extension(
    pay, paid, personal, other
):
    # With investment income, net pay saves at least as much as relief
    # at source. Without it, the last worker has £16,211 pension excess.
    # £26,972 + £16,211 - £37,700 = £5,483 charged at 40% instead of 20%.
    without_investment = 1_096.60 if pay == 97_378 else 0
    people = [
        worker(pay, paid, personal_pension_contributions=personal, **income)
        for income in (other, {})
    ]
    assert simulate(2025, people).calculate(PAYMENT, 2025) == pytest.approx(
        [0, without_investment], abs=0.01
    )


def test_allowance_must_cover_wages_first_from_2027():
    # After net pay the wages no longer reach the higher rate.
    person = worker(
        51_270,
        1_000,
        personal_pension_contributions=2_000,
        savings_interest_income=4_000,
    )
    assert simulate(2027, [person]).calculate(PAYMENT, 2027)[0] == pytest.approx(
        300, abs=0.01
    )


@pytest.mark.parametrize("pay", [51_269.99, 51_270.01])
def test_penny_either_side_of_higher_rate_after_net_pay(pay):
    person = worker(
        pay, 1_000, personal_pension_contributions=2_000, savings_interest_income=4_000
    )
    assert simulate(2025, [person]).calculate(PAYMENT, 2025)[0] == pytest.approx(
        0, abs=0.01
    )


@pytest.mark.parametrize(
    "region, person, name, own",
    [
        (
            "LONDON",
            worker(5_000, 5_000, private_pension_income=40_000),
            "adjusted_net_income",
            40_000,
        ),
        (
            "LONDON",
            worker(12_570, 12_570, property_income=30_000),
            "adjusted_net_income",
            30_000,
        ),
        (
            "LONDON",
            worker(0, 3_000, self_employment_income=30_000),
            "adjusted_net_income",
            27_000,
        ),
        *[
            (region, person, name, amount)
            for region, person, gross, taxable in [
                ("LONDON", worker(30_000), 30_000, 16_830),
                ("WALES", worker(60_000, 50_000), 60_000, 0),
            ]
            for name, amount in [
                ("net_income", gross),
                ("net_income_before_trade_loss_relief", gross),
                ("non_savings_income_after_allowances", taxable),
                ("earned_taxable_income", taxable),
            ]
        ],
        ("WALES", worker(60_000, 50_000), "earned_income_tax", 0),
        ("WALES", worker(60_000, 50_000), "income_tax_pre_charges", 0),
    ],
)
def test_supplied_totals_when_income_remains(region, person, name, own):
    # All the contributions save at least basic rate tax. An omitted
    # value reads as zero when someone else supplies the column (#3350).
    people = [
        person,
        {**person, name: 0},
        {**person, name: own},
        worker(20_000, 0, **{name: 20_000}),
    ]
    homes = [[f"person_{i}"] for i in range(len(people))]
    payment = simulate(2025, people, region, households=homes).calculate(PAYMENT, 2025)
    assert payment[:3] == pytest.approx([0, 0, 0], abs=0.01)


@pytest.mark.parametrize("region", ["LONDON", "WALES"])
def test_no_payment_for_relief_that_net_pay_already_gave(region):
    """Net pay saves these people more than relief at source could. For the first,
    tax is £8,780.13 without it, with £10,270 of the allowance on dividends, and
    £6,924.75 with it. That saves £1,855.38. Relief at source gives at most
    £1,632.50."""
    people = [
        worker(
            40_000,
            6_000,
            personal_pension_contributions=8_000,
            dividend_income=20_000,
        ),
        worker(
            38_500,
            1_000,
            personal_pension_contributions=5_000,
            dividend_income=20_000,
        ),
        worker(
            40_000,
            1_500,
            personal_pension_contributions=2_000,
            savings_interest_income=20_000,
            self_employment_income=-1_500,
        ),
    ]
    homes = [[f"person_{i}"] for i in range(len(people))]
    payment = simulate(2025, people, region, households=homes).calculate(PAYMENT, 2025)
    assert payment == pytest.approx([0, 0, 0], abs=0.01)


@pytest.mark.parametrize("wages", [20_000, 30_000, 40_000, 50_000])
def test_entered_step_five_tax_does_not_hide_net_pay_relief(wages):
    # Interest is within the savings allowance. All £600 saves 20%.
    person = worker(
        wages,
        personal_pension_contributions=1_000,
        savings_interest_income=500,
        income_tax_pre_charges=(wages - 600 - 12_570) * 0.2,
    )
    sim = simulate(2025, [person], "NORTH_WEST")
    assert sim.calculate(PAYMENT, 2025)[0] == pytest.approx(0, abs=0.01)


def test_correct_zero_tax_still_triggers_missing_input_safeguard():
    # The law gives £120, but a supplied zero also represents missing tax (#3350).
    sim = simulate(2025, [worker(12_000, income_tax_pre_charges=0)])
    assert sim.calculate(PAYMENT, 2025)[0] == pytest.approx(0, abs=0.01)


def test_entered_tax_results_on_basic_rate_workers():
    wages = np.random.default_rng(3347).integers(20_000, 45_001, 200).tolist()
    people = [
        worker(w, personal_pension_contributions=1_000, savings_interest_income=500)
        for w in wages
    ]
    homes = [[f"person_{i}"] for i in range(len(people))]
    expected = simulate(2025, people, households=homes).calculate(PAYMENT, 2025)
    assert expected == pytest.approx(np.zeros(len(people)), abs=0.01)
    taxable = np.array(wages) - 600 - 12_570
    tax = taxable * 0.2
    zero = np.zeros_like(tax)
    for name, values in {
        "income_tax_pre_charges": tax,
        "income_tax": tax,
        "earned_income_tax": tax,
        "savings_income_tax": zero,
        "dividend_income_tax": zero,
        "property_income_tax": zero,
        "earned_taxable_income": taxable,
        "non_savings_income_after_allowances": taxable,
        "non_savings_taxable_income": taxable,
        "personal_allowance": zero + 12_570,
        "allowances": zero + 13_170,
        "received_allowances_earned_income": zero + 13_170,
        "received_allowances_savings_income": zero,
        "received_allowances_dividend_income": zero,
        "savings_allowance": zero + 1_000,
        "basic_rate_savings_income_pre_starter": zero + 500,
        "savings_starter_rate_income": zero,
        "basic_rate_savings_income": zero,
        "higher_rate_savings_income": zero,
        "add_rate_savings_income": zero,
        "personal_pension_contributions_tax": zero,
        "total_income": np.array(wages) - 600 + 500,
        "total_income_charged_to_tax": np.array(wages) - 600 + 500,
        "taxable_pension_income": zero,
        "taxable_property_income_after_allowances": zero,
        "taxable_employment_income": wages,
        "taxable_self_employment_income": zero,
        "taxable_property_income": zero,
        "taxable_miscellaneous_income": zero,
        "taxable_social_security_income": zero,
        "taxable_savings_interest_income": np.full_like(tax, 500),
        "taxable_dividend_income": zero,
    }.items():
        entered = [{**p, name: value} for p, value in zip(people, values)]
        sim = simulate(2025, entered, households=homes)
        assert sim.calculate(PAYMENT, 2025) == pytest.approx(expected, abs=0.01), name


@pytest.mark.parametrize(
    "income, result, amount, payment",
    [
        # £600 of allowance moves to savings above the £5,000 and £1,000 bands.
        ("savings_interest_income", "savings_income_tax", 280, 0),
        ("savings_interest_income", "basic_rate_savings_income", 1_400, 0),
        ("savings_interest_income", "received_allowances_savings_income", 600, 0),
        # On £8,000 of dividends, £6,900 is taxable at 8.75%. Net pay saves £52.50.
        ("dividend_income", "dividend_income_tax", 603.75, 67.50),
        ("dividend_income", "received_allowances_dividend_income", 600, 67.50),
    ],
)
def test_entered_investment_results_are_local(income, result, amount, payment):
    people = [
        worker(12_570, **{income: 8_000, result: amount}),
        worker(13_000),
    ]
    sim = simulate(2025, people, households=[["person_0"], ["person_1"]])
    assert sim.calculate(PAYMENT, 2025) == pytest.approx([payment, 34], abs=0.01)
    assert sim.calculate(result, 2025)[0] == pytest.approx(amount, abs=0.01)


@pytest.mark.parametrize(
    "result, entered, other_home",
    [
        (None, None, 67.50),
        ("income_tax_pre_charges", [134, 0, 603.75], 67.50),
        # An entered nil total gives the third person nothing (#3350).
        ("earned_income_tax", [134, 0, 0], 0),
        ("earned_taxable_income", [670, 0, 0], 0),
    ],
)
def test_entered_tax_that_changes_an_election(result, entered, other_home):
    # £13,700 less £460 and £12,570 leaves £670, taxed £134. The £460 saved
    # £92, all that relief at source would give. The entered tax hides what an
    # election costs the spouse, so the model makes one that it otherwise
    # doesn't. Another home with its own right tax entered is still paid:
    # £120 less 8.75% of £600 of dividends.
    people = [
        worker(13_700, 460),
        worker(12_400, 0),
        worker(12_570, dividend_income=8_000),
    ]
    if result:
        for person, amount in zip(people, entered):
            person[result] = amount
    homes = [["person_0", "person_1"], ["person_2"]]
    simulation = simulate(2025, people, benunits=homes, households=homes)
    assert simulation.calculate(PAYMENT, 2025) == pytest.approx(
        [0, 0, other_home], abs=0.01
    )


@pytest.mark.parametrize(
    "pay, paid, others",
    [
        # Without a Personal Allowance (ITA 2007 s. 56) all the contributions
        # saved 20%.
        (12_000, 12_000, dict(personal_allowance=0)),
        (12_000, 600, dict(personal_allowance=0, personal_pension_contributions=100)),
        # The pension relief is the only allowance.
        (12_000, 12_000, dict(allowances=12_000)),
        (12_000, 600, dict(allowances=700, personal_pension_contributions=100)),
    ],
)
def test_no_payment_for_someone_entered_without_an_allowance(pay, paid, others):
    # The second home has the usual allowance, entered in the same column.
    name = next(iter(others))
    usual = {"personal_allowance": 12_570, "allowances": 13_170}[name]
    people = [worker(pay, paid, **others), worker(12_000, **{name: usual})]
    simulation = simulate(2025, people, households=[["person_0"], ["person_1"]])
    assert simulation.calculate(PAYMENT, 2025) == pytest.approx([0, 120], abs=0.01)


@pytest.mark.parametrize("allowance, expected", [(12_569, 120), (12_568, 0)])
def test_an_entered_allowance_may_differ_by_a_pound(allowance, expected):
    person = worker(12_000, personal_allowance=allowance)
    assert simulate(2025, [person]).calculate(PAYMENT, 2025)[0] == expected


@pytest.mark.parametrize(
    "names",
    [
        ["personal_allowance"],
        ["allowances", "received_allowances_earned_income"],
        ["marriage_allowance_tax_reduction"],
        ["income_tax", "savings_allowance"],
    ],
)
def test_right_entries_that_change_nothing_keep_the_payment(names):
    # A couple with no tax to share, and a single person.
    people = [worker(12_000), worker(12_000, 0), worker(13_000)]
    homes = [["person_0", "person_1"], ["person_2"]]
    calculated = simulate(2025, people, benunits=homes, households=homes)
    entered = [
        {**person, **{name: calculated.calculate(name, 2025)[i] for name in names}}
        for i, person in enumerate(people)
    ]
    simulation = simulate(2025, entered, benunits=homes, households=homes)
    assert simulation.calculate(PAYMENT, 2025) == pytest.approx([120, 0, 34], abs=0.01)


def test_the_comparison_keeps_no_arrays(monkeypatch):
    # policyengine-core keeps every branch until household net income is done.
    made = []
    get_branch = Simulation.get_branch

    def recording(simulation, name="branch", *args, **kwargs):
        branch = get_branch(simulation, name, *args, **kwargs)
        # A name in use gets underscores.
        made.append((name.rstrip("_"), branch))
        return branch

    monkeypatch.setattr(Simulation, "get_branch", recording)
    simulation = simulate(
        2025,
        [worker(12_000), worker(30_000, 0)],
        households=[["person_0"], ["person_1"]],
    )
    simulation.calculate("household_net_income", 2025)
    # The simulation keeps the tax without wages, and without any earnings, for
    # its means tests to share. The payment's own calculations are not kept.
    shared = list(getattr(simulation, SHARED_CALCULATIONS).values())
    assert len(shared) == 2
    for name in ("means_test_adjusted_inputs", "low_earners_pension_payment"):
        branches = [
            branch
            for made_as, branch in made
            if made_as == name and not any(branch is kept for kept in shared)
        ]
        assert branches
        for branch in branches:
            assert not any(p._holders for p in branch.populations.values()), name


@pytest.mark.parametrize(
    "outside, calculations",
    [(False, 4), (True, 6)],
    ids=["the model's own formulas", "a formula from outside the model"],
)
def test_each_tax_calculation_weighs_two_cases(monkeypatch, outside, calculations):
    """The contributor pays £2,000 into a net pay scheme and £8,000 gross into a
    personal pension relieved at source. They give part of their allowance to
    their spouse, as they may, though it gains them nothing: both pay the basic
    rate. Relief at source raises their rate limits, with the net pay and
    without it.

    The payment works their tax out again in six cases: without the net pay
    and with it, rate limits not raised; without it, limits raised, to see
    whether they could still elect; with it, limits raised; Step 3's relief at
    source; and Step 3 with the limits extended. A calculation holds their
    household twice and weighs two cases, so the first two take one, the next
    two another, and Step 3 one for each of its two, since the second needs the
    first. Where a formula comes from outside the model's own code, it could
    read beyond a household, so each case takes a calculation of its own."""
    contributor = worker(
        56_000,
        2_000,
        personal_pension_contributions=8_000,
        makes_marriage_allowance_election=True,
    )
    # A household without contributions, which the payment leaves out.
    people = [contributor, worker(20_000, 0), worker(30_000, 0)]
    homes = [["person_0", "person_1"], ["person_2"]]
    simulation = simulate(2025, people, benunits=homes, households=homes)
    formula = simulation.tax_benefit_system.get_variable(PAYMENT).get_formula()
    monkeypatch.setitem(
        formula.__globals__, "uses_outside_definition", lambda person: outside
    )
    simulation.calculate("income_tax", 2025)
    made = []
    get_branch = Simulation.get_branch

    def recording(simulation, name="branch", *args, **kwargs):
        # A name in use gets underscores.
        made.append((simulation.branch_name.rstrip("_"), name.rstrip("_")))
        return get_branch(simulation, name, *args, **kwargs)

    monkeypatch.setattr(Simulation, "get_branch", recording)
    # Relief at source would give £400 on the £2,000, all of which net pay
    # saved them at the basic rate.
    np.testing.assert_allclose(
        simulation.calculate(PAYMENT, 2025), [0, 0, 0], atol=0.01
    )
    assert made.count((PAYMENT, "means_test_adjusted_inputs")) == calculations


@pytest.mark.parametrize(
    "outside, calculations",
    [(False, 5), (True, 7)],
    ids=["the model's own formulas", "a formula from outside the model"],
)
def test_an_election_barred_despite_relief_at_source(
    monkeypatch, outside, calculations
):
    """The contributor pays £50,000 of their £60,000 into a net pay scheme and
    £5,000 gross into a personal pension relieved at source, and gives part of
    their allowance to their spouse on £30,000. Without the net pay the £5,000
    raises their basic rate limit to £42,700 (FA 2004 s. 192(4)), but their
    pay above £55,270 is still taxed at the higher rate, so they couldn't elect
    (ITA 2007 s. 55C(1)(c)). Without the net pay, tax is £8,540 + £4,730 x 40%
    = £10,432, all of which the net pay saves. Step 3 gives £10,000 at the
    basic rate and £946 of higher rate relief: £10,432 less the £9,486 due with
    the limit raised by all £55,000. The payment is £10,946 - £10,432 = £514,
    as it is without the personal pension.

    The first four cases take two calculations. The election is then barred,
    so the tax without the net pay is worked out again without it, alone, for
    the limit that relief at source raises. The tax without the net pay with
    that limit is weighed with Step 3's relief at source; the tax with the net
    pay was the fourth case. Step 3 with the limit extended takes the last
    calculation."""
    contributor = worker(60_000, 50_000, personal_pension_contributions=5_000)
    # A household without contributions, which the payment leaves out.
    people = [contributor, worker(30_000, 0), worker(30_000, 0)]
    homes = [["person_0", "person_1"], ["person_2"]]
    simulation = simulate(2025, people, benunits=homes, households=homes)
    formula = simulation.tax_benefit_system.get_variable(PAYMENT).get_formula()
    monkeypatch.setitem(
        formula.__globals__, "uses_outside_definition", lambda person: outside
    )
    simulation.calculate("income_tax", 2025)
    made = []
    get_branch = Simulation.get_branch

    def recording(simulation, name="branch", *args, **kwargs):
        # A name in use gets underscores.
        made.append((simulation.branch_name.rstrip("_"), name.rstrip("_")))
        return get_branch(simulation, name, *args, **kwargs)

    monkeypatch.setattr(Simulation, "get_branch", recording)
    np.testing.assert_allclose(
        simulation.calculate(PAYMENT, 2025), [514, 0, 0], atol=0.01
    )
    elects = simulation.calculate("makes_marriage_allowance_election", 2025)
    assert elects.tolist() == [True, False, False]
    assert made.count((PAYMENT, "means_test_adjusted_inputs")) == calculations


@pytest.mark.parametrize(
    "contributor, spouse, expected",
    [
        # Without the investment relief the Marriage Allowance covers £252 of the
        # tax: £154 less £34 is saved, all that relief at source would give.
        (dict(pay=14_600, paid=600, investment=250), {"age": 40}, 0),
        (dict(pay=20_000, paid=6_000, investment=250), {"age": 40}, 0),
        # The Marriage Allowance covers all the tax with and without the £600.
        (dict(pay=13_700, paid=600, investment=50), {"age": 40}, 120),
        # £34 of the £286 is left without the £600, so £34 is saved.
        (dict(pay=14_000, paid=600, investment=100), {"age": 40}, 86),
        # A landlord's finance costs: £286 less £86 is saved.
        (dict(pay=10_000, paid=1_000, investment=300, landlord=True), None, 0),
        # The same with the married couple's allowance.
        (
            dict(pay=10_000, paid=1_000, landlord=True, married=4_360),
            {"age": 92, "state_pension": 9_000},
            0,
        ),
    ],
)
def test_other_reductions_when_two_are_left_out(contributor, spouse, expected):
    # s. 193A(2)(b) asks what would have been saved had the person had neither
    # reduction, so the others are set against the tax those two used.
    person = worker(contributor["pay"], contributor["paid"])
    if investment := contributor.get("investment"):
        person["other_tax_credits"] = investment
        person["community_investment_tax_relief"] = investment
    if contributor.get("landlord"):
        person.update(property_income=6_000, property_finance_costs=2_000)
    if allowance := contributor.get("married"):
        person.update(age=70, married_couples_allowance=allowance)
    people = [person] + ([spouse] if spouse else [])
    family = [[f"person_{i}" for i in range(len(people))]]
    payment = simulate(2025, people, benunits=family).calculate(PAYMENT, 2025)
    assert payment[0] == pytest.approx(expected, abs=0.01)


def test_scottish_property_income_counts_for_the_limits():
    # From 2027-28 property income still bears Scottish rates (Scotland Act 1998
    # s. 80C(2B)), so it can bring the higher limits of s. 192(4A).
    person = worker(
        31_056.83,
        2_391.12,
        personal_pension_contributions=11_907.59,
        property_income=9_389.90,
        self_employment_income=2_808.55,
    )
    assert simulate(2028, [person], "SCOTLAND").calculate(PAYMENT, 2028)[0] == 0


def test_income_exactly_at_the_limit_brings_no_higher_limit():
    person = worker(
        49_515.95,
        37_302.71,
        dividend_income=17_372.23,
        property_income=823.19,
        gift_aid=95.64,
    )
    assert simulate(2026, [person]).calculate(PAYMENT, 2026)[0] == 0


def test_no_payment_when_only_the_tax_shows_that_there_is_no_allowance():
    # £12,000 less £600 taxed from the first pound: £2,280.
    person = worker(12_000, income_tax_pre_charges=2_280)
    assert simulate(2025, [person]).calculate(PAYMENT, 2025)[0] == 0


@pytest.mark.parametrize(
    "name, entered",
    [
        # ITA 2007 s. 23 takes net pay contributions off before net income; the
        # model's net income is before them.
        ("net_income", (13_000, 12_000, 10_000)),
        ("net_income_before_trade_loss_relief", (13_000, 12_000, 10_000)),
        # Adjusted net income is after them.
        ("adjusted_net_income", (7_000, 10_000, 5_000)),
    ],
)
def test_no_payment_when_an_entered_income_total_is_another(name, entered):
    # The law gives £0, £114 and £514. The last home's entry is the model's own.
    people = [worker(14_000, 1_000), worker(20_000, 8_000), worker(60_000, 50_000)]
    people = [{**person, name: value} for person, value in zip(people, entered)]
    own = 12_400 if name == "adjusted_net_income" else 13_000
    people.append(worker(13_000, **{name: own}))
    homes = [[f"person_{i}"] for i in range(4)]
    payment = simulate(2025, people, households=homes).calculate(PAYMENT, 2025)
    assert payment == pytest.approx([0, 0, 0, 34], abs=0.01)


@pytest.mark.parametrize("interest", [4.76, 5])
def test_rounding_in_the_income_left_does_not_stop_the_payment(interest):
    # The model takes 0.16% off pay from 2029-30, when employers lose the salary
    # sacrifice saving: £52,344.80. £8,496.24 + £3,490.41 less £11,736.31.
    person = worker(
        52_428.69,
        42_481.21,
        savings_interest_income=interest,
        dividend_income=12_801.75,
    )
    payment = simulate(2029, [person], "NORTHERN_IRELAND").calculate(PAYMENT, 2029)
    assert payment[0] == pytest.approx(250.34, abs=0.02)


@pytest.mark.parametrize("reverse", [False, True])
def test_source_pennies_at_the_higher_rate_limit(reverse):
    # £20,000 annual allowance excess. Above the limit the extra relief
    # offsets £4,000 of charge. A leaves £1.08 of pay, B leaves 1p.
    gift = dict(
        employer_pension_contributions=29_731, gift_aid=0.06, capital_gains=10_000
    )
    loss = dict(
        employer_pension_contributions=29_730,
        benefits_in_kind=18_398.18,
        trading_loss=46_753.76,
        charitable_investment_gifts=42_453.36,
    )
    # Gross Gift Aid raises £37,700 to £37,700.075. B's deductions
    # leave precisely £50,270 at £121,078.94 of wages.
    for penny, due in [
        (-1, [0, 0]),
        (0, [0, 0]),
        (1, [2_513.78, 2_514]),
        (2, [2_513.78, 2_514]),
    ]:
        people = [
            worker(50_270.07 + penny / 100, 50_269, **gift),
            worker(121_078.94 + penny / 100, 50_270, **loss),
        ]
        if reverse:
            people.reverse()
            due.reverse()
        sim = simulate(
            2026,
            [*people, worker(12_000)],
            households=[["person_0", "person_1"], ["person_2"]],
        )
        assert sim.calculate(PAYMENT, 2026) == pytest.approx([*due, 120], abs=0.01)


@pytest.mark.parametrize("pension,due", [(100.109375, 0), (100.11, 2_514)])
def test_loss_with_a_fraction_of_a_penny_at_the_higher_rate_limit(pension, due):
    # Pension less loss is nothing, or £0.000625 above the £50,270 limit. Above
    # it, £10,054 of relief and £4,000 less charge exceed the £11,540 saved.
    person = worker(
        50_270,
        50_270,
        employer_pension_contributions=29_730,
        private_pension_income=pension,
        trading_loss=100.109375,
    )
    payment = simulate(2026, [person]).calculate(PAYMENT, 2026)[0]
    assert payment == pytest.approx(due, abs=0.02)


@pytest.mark.parametrize("penny,due", [(-1, 0), (0, 0), (1, 637.52)])
def test_reported_state_pension_at_the_higher_rate_limit(penny, due):
    # £41,887.60 of pay and £161.20 a week of State Pension are £50,270. The
    # limit isn't passed, and £8,377.52 of relief is less than the £11,740 of
    # tax saved: £7,540, £4,000 of the annual allowance charge and the £200 charge
    # on Winter Fuel Payment. A penny above it, the allowance charge falls by
    # £4,000 with relief at source too.
    person = worker(
        41_887.60 + penny / 100,
        41_887.60,
        age=68,
        employer_pension_contributions=38_112.40,
        state_pension_reported=8_382.40,
    )
    payment = simulate(2026, [person]).calculate(PAYMENT, 2026)[0]
    assert payment == pytest.approx(due, abs=0.02)


@pytest.mark.parametrize("override,due", [({}, 0), ({"net_income": 50_270.01}, 2_514)])
def test_entered_penny_above_limit(override, due):
    person = worker(50_270, 50_270, employer_pension_contributions=29_730, **override)
    assert simulate(2026, [person]).calculate(PAYMENT, 2026)[0] == pytest.approx(
        due, abs=0.01
    )
