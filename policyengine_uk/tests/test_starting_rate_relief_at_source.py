"""Relief at source leaves the starting rate for savings alone (#3586).

ITA 2007 s. 12 taxes savings at 0% in the first £5,000 of income after the
allowance. FA 2004 s. 192 gives relief at source at the relevant rate
without raising that limit. The model's income_tax includes provider relief.
"""

import numpy as np
import pytest

from policyengine_uk import Simulation

WAGES, INTEREST, DIVIDENDS = (
    "employment_income",
    "savings_interest_income",
    "dividend_income",
)
AT_SOURCE, NET_PAY = "personal_pension_contributions", "employee_pension_contributions"


def simulate(year, households, region="LONDON", reform=None):
    people, benunits, homes = {}, {}, {}
    for h, members in enumerate(households):
        names = [f"p{h}_{i}" for i in range(len(members))]
        for name, facts in zip(names, members):
            people[name] = {
                "age": {year: 45},
                **{fact: {year: value} for fact, value in facts.items()},
            }
        benunits[f"b{h}"] = {"members": names}
        homes[f"h{h}"] = {"members": names, "region": {year: region}}
    return Simulation(
        situation=dict(people=people, benunits=benunits, households=homes),
        reform=reform,
    )


def tax(year, households, **kwargs):
    sim = simulate(year, households, **kwargs)
    return np.asarray(sim.calculate("income_tax", year), dtype=float)


SAVER = {WAGES: 17_570, INTEREST: 6_000}


def test_a_contribution_does_not_give_the_starting_rate_back():
    """Wages of £17,570 fill the £5,000 band after the £12,570 allowance: £1,000
    of tax. £1,000 of the interest is in the savings allowance and £5,000 bears
    20%, £1,000. Relief at source on £5,000 is £1,000, and on £2,000 £400.
    Net pay on £5,000 does lower wages, so all the interest is free."""
    people = [
        SAVER,
        {**SAVER, AT_SOURCE: 5_000},
        {**SAVER, AT_SOURCE: 2_000},
        {**SAVER, NET_PAY: 5_000},
    ]
    assert tax(2026, [[person] for person in people]) == pytest.approx(
        [2_000, 1_000, 1_600, 0], abs=0.01
    )


def test_wages_below_and_part_way_into_the_band():
    """Wages of £13,000 use £430 of the band. Interest of £12,000 has £4,570 at
    0% and £1,000 in the allowance, and £6,430 bears 20%: with £86 on wages,
    £1,372. A £5,000 contribution takes off £1,000. Wages of £12,000 use none:
    £570 of allowance and £6,000 come off the interest, which leaves £5,430 at
    20%, £1,086, less £1,000."""
    people = [
        {WAGES: wages, INTEREST: 12_000, AT_SOURCE: paid}
        for wages in (13_000, 12_000)
        for paid in (0, 5_000)
    ]
    assert tax(2026, [[person] for person in people]) == pytest.approx(
        [1_372, 372, 1_086, 86], abs=0.01
    )


@pytest.mark.parametrize("region", ["LONDON", "WALES", "NORTHERN_IRELAND"])
@pytest.mark.parametrize(
    "year, allowance", [(2015, 10_600), (2016, 11_000), (2019, 12_500), (2024, 12_570)]
)
def test_basic_rate_savers_get_twenty_per_cent(year, allowance, region):
    """200 drawn savers with at most £30,000 of income: 20% off, down to nil."""
    rng = np.random.default_rng(year)
    wages = np.round(rng.uniform(4_000, 20_000, 200), 2)
    interest = np.round(rng.uniform(0, 10_000, 200), 2)
    paid = np.round(rng.uniform(0, 1, 200) * np.maximum(3_600, wages) * 0.6, 2)
    paid[:10], interest[10:20] = 0, 0
    left = np.maximum(0, wages - allowance)
    savings = np.maximum(0, interest - np.maximum(0, allowance - wages))
    nil = np.maximum(0, 5_000 - left) + (1_000 if year >= 2016 else 0)
    law = 0.2 * (left + np.maximum(0, savings - nil))
    model = tax(
        year,
        [
            [{WAGES: float(w), INTEREST: float(i), AT_SOURCE: float(p)}]
            for w, i, p in zip(wages, interest, paid)
        ],
        region=region,
    )
    assert model == pytest.approx(np.maximum(0, law - 0.2 * paid), abs=0.02)


@pytest.mark.parametrize(
    "wages, interest, paid, expected",
    [
        # Wages use the whole £5,000 band: £1,000 and £1,200, less £100.
        (15_600, 6_000, 0, 2_200),
        (15_600, 6_000, 500, 2_100),
        # Wages use £2,000 of it: £400 and 20% x (£6,000 - £3,000), less £200.
        (12_600, 6_000, 0, 1_000),
        (12_600, 6_000, 1_000, 800),
        # Relief of £800 is more than the £400 on wages.
        (12_600, 0, 4_000, 0),
    ],
)
@pytest.mark.parametrize("dividends", [0, 9_000])
def test_2015_dividends_leave_the_starting_rate_alone(
    wages, interest, paid, expected, dividends
):
    """£9,000 of dividends carry a credit of £1,000, which is the 10% due on
    £10,000. So they add no tax beside income in the basic rate band."""
    person = {
        WAGES: wages,
        INTEREST: interest,
        DIVIDENDS: dividends,
        AT_SOURCE: paid,
    }
    assert tax(2015, [[person]])[0] == pytest.approx(expected, abs=0.01)


@pytest.mark.parametrize(
    "year, allowance", [(2015, 10_600), (2016, 11_000), (2017, 11_500)]
)
def test_scotland_before_the_starter_band(year, allowance):
    person = {WAGES: allowance + 430, INTEREST: 12_000, AT_SOURCE: 5_000}
    savings_allowance = 0 if year == 2015 else 1_000
    expected = 0.2 * (430 + 12_000 - 4_570 - savings_allowance) - 1_000
    assert tax(year, [[person]], region="SCOTLAND")[0] == pytest.approx(
        expected, abs=0.01
    )


def test_scotland_keeps_the_same_limit():
    """Wages of £21,570 use up the band for Scottish taxpayers too. They leave
    £9,000, and a £5,000 contribution comes off the 20% slice of it alone, above
    the £3,967 starter band. So £6,000 of interest bears £1,000 either way, and
    the contribution saves £1,000."""
    person = {WAGES: 21_570, INTEREST: 6_000}
    bills = tax(2026, [[person], [{**person, AT_SOURCE: 5_000}]], region="SCOTLAND")
    # £3,967 x 19% + £5,033 x 20% + £5,000 x 20%.
    assert bills == pytest.approx([2_760.33, 1_760.33], abs=0.01)


def test_dividend_and_scottish_starter_shortfalls_keep_the_unadjusted_limit():
    """Neither shortfall should push tax above the legal amount (#3346).
    The first person's bill in law is £77.25: £1,486 on
    wages, £1,000 on interest and £591.25 on dividends, less £3,000."""
    dividends = {WAGES: 20_000, INTEREST: 6_000, DIVIDENDS: 6_000, AT_SOURCE: 15_000}
    assert tax(2026, [[dividends]])[0] <= 77.25
    # In law £3,967 x 19% + £1,033 x 20% + £5,000 x 20% - £1,000 = £960.33.
    scot = {**SAVER, AT_SOURCE: 5_000}
    assert tax(2026, [[scot]], region="SCOTLAND")[0] <= 960.33


@pytest.mark.parametrize(
    "paid, interest, dividends, expected",
    [
        (5_033, 6_000, 0, 1_753.73),
        (5_034, 6_000, 0, 1_753.53),
        (9_000, 6_000, 0, 960.33),
        (9_000, 1_100, 0, 0),
        (9_000, 6_000, 1_500, 1_067.83),
        (6_000, 6_000, 0, 1_560.33),
    ],
)
def test_scottish_starter_relief(paid, interest, dividends, expected):
    # £3,967 at 19% and £5,033 at 20% give £1,760.33 before provider
    # relief of 20% of paid. Add 20% above £1,000 interest and 10.75%
    # above £500 dividends. The £20 on £100 cannot absorb £39.67.
    person = {WAGES: 21_570, INTEREST: interest, DIVIDENDS: dividends, AT_SOURCE: paid}
    assert tax(2026, [[person]], region="SCOTLAND")[0] == pytest.approx(
        expected, abs=0.01
    )


def test_scottish_relief_exhausts_interest_before_taxable_dividends():
    # £960.33 on wages + £1,000 on interest + £32.25 on dividends
    # is less than the £2,000 provider relief. The model floors tax at zero.
    person = {**SAVER, DIVIDENDS: 800, AT_SOURCE: 10_000}
    assert tax(2026, [[person]], region="SCOTLAND")[0] == 0


def test_announced_2027_interest_rate():
    """Budget 2026 announcement for 2027-28: £5,000 at 20%, £1,000,
    and £5,000 of interest at 24%, £1,200,
    less £1,000."""
    people = [[{**SAVER, AT_SOURCE: p}] for p in (0, 100, 5_000)]
    assert tax(2027, people) == pytest.approx([2_200, 2_180, 1_200], abs=0.01)


def test_enacted_2027_interest_rate():
    # Finance Act 2026 s. 5. £1,000 + £5,000 × 22% - £20.
    reform = {
        "gov.hmrc.income_tax.rates.savings.basic": {"2027-01-01.2028-12-31": 0.22}
    }
    assert tax(2027, [[{**SAVER, AT_SOURCE: 100}]], reform=reform)[0] == pytest.approx(
        2_080, abs=0.01
    )


def test_marriage_allowance_election_changes_both_bills():
    # The saver gets £1,260 × 20%. The spouse pays 20% on
    # £12,000 - (£12,570 - £1,260) = £690 (ITA 2007 ss. 55A–55C).
    couple = [{**SAVER, AT_SOURCE: 5_000}, {WAGES: 12_000}]
    assert tax(2026, [couple]) == pytest.approx([748, 138], abs=0.01)


def test_a_partners_contribution_does_not_move_a_savers_band():
    paid = {WAGES: 20_000, AT_SOURCE: 5_000}
    alone, with_partner = tax(2026, [[SAVER], [SAVER, paid]])[:2]
    assert alone == with_partner == pytest.approx(2_000, abs=0.01)


def test_interest_absorbs_relief_above_taxable_wages():
    # £1,000 each on wages and interest. Only the £501 case adds
    # dividend tax, at 10.75% on £1 (ITA 2007 s. 13A).
    pairs = [(p, d) for p in (4_999, 5_000, 5_001) for d in (0, 1, 500, 501)]
    households = [[{**SAVER, AT_SOURCE: p, DIVIDENDS: d}] for p, d in pairs]
    expected = [2_000 - 0.2 * p + 0.1075 * max(0, d - 500) for p, d in pairs]
    assert tax(2026, households) == pytest.approx(expected, abs=0.01)


def test_dividends_still_move_the_allowance_for_the_least_tax():
    """Compare fixed incomes before and after a £3,600 contribution.
    Check the 20% cap where taxable wages cover the contribution."""
    rng = np.random.default_rng(12)
    people = [
        {
            WAGES: round(float(rng.uniform(5_000, 22_000)), 2),
            INTEREST: round(float(rng.uniform(0, 9_000)), 2),
            DIVIDENDS: round(float(rng.uniform(0, 9_000)), 2),
        }
        for _ in range(150)
    ]
    paid = [{**person, AT_SOURCE: 3_600} for person in people]
    before = tax(2026, [[person] for person in people])
    after = tax(2026, [[person] for person in paid])
    within = np.array([person[WAGES] >= 12_570 + 3_600 for person in people])
    assert within.sum() > 30
    assert (before - after <= 720.01)[within].all()
    assert (after <= before + 0.01).all()


def test_a_reform_of_the_limit():
    """With a £7,000 limit, £2,000 of the band is left above £17,570 of wages:
    £3,000 of interest bears 20%, £600, with £1,000 on wages, less £1,000."""
    reform = {
        "gov.hmrc.income_tax.rates.savings_starter_rate.allowance": {
            "2026-01-01.2027-12-31": 7_000
        }
    }
    bills = tax(2026, [[SAVER], [{**SAVER, AT_SOURCE: 5_000}]], reform=reform)
    assert bills == pytest.approx([1_600, 600], abs=0.01)


ENACTED_SAVINGS_RATE = {
    "gov.hmrc.income_tax.rates.savings.basic": {"2027-01-01.2035-12-31": 0.22}
}


@pytest.mark.parametrize(
    "reform, expected",
    [(None, [7_700, 2_880]), (ENACTED_SAVINGS_RATE, [7_100, 2_640])],
)
def test_2027_savings_rates_with_full_and_partial_starting_bands(reform, expected):
    # £1,000 on wages less £500 relief, plus £30,000 of taxable interest.
    # £200 on wages less £200 relief, plus £17,000 - £4,000 - £1,000
    # of interest. Budget 2026 assumes 24%, FA 2026 s. 5 enacts 22%.
    homes = [
        [{WAGES: 17_570, INTEREST: 31_000, AT_SOURCE: 2_500}],
        [{WAGES: 13_570, INTEREST: 17_000, AT_SOURCE: 1_000}],
    ]
    assert tax(2027, homes, reform=reform) == pytest.approx(expected, abs=0.01)


@pytest.mark.parametrize(
    "election, expected",
    [(None, [748, 251.80]), (True, [748, 251.80]), (False, [1_000, 0])],
)
def test_marriage_allowance_with_one_pound_of_unused_allowance(election, expected):
    # ITA 2007 ss. 55B–55C. The £252 reduction costs the spouse
    # (£1,260 - £1) × 20%. The model elects for a saving of 20p
    # unless the couple supplies its actual choice.
    spouse = {WAGES: 12_569}
    if election is not None:
        spouse["makes_marriage_allowance_election"] = election
    couple = [{**SAVER, AT_SOURCE: 5_000}, spouse]
    assert tax(2026, [couple]) == pytest.approx(expected, abs=0.01)


@pytest.mark.parametrize(
    "year, reform, bill",
    [
        (2026, None, 1_960.33),
        (2027, None, 2_158.97),
        (2027, ENACTED_SAVINGS_RATE, 2_058.97),
        (2028, None, 2_158.11),
    ],
)
def test_a_scottish_saver_gets_the_whole_relief_at_every_savings_rate(
    year, reform, bill
):
    """£5,000 of taxable wages bears 19% and 20%, and £5,000 of the interest the
    savings rate: 20% in 2026-27, 24% from 2027-28, or 22% as Finance Act 2026
    enacted it. Relief at source on £5,000 is £1,000 whichever rate applies."""
    people = [SAVER, {**SAVER, AT_SOURCE: 5_000}]
    assert tax(
        year, [[person] for person in people], region="SCOTLAND", reform=reform
    ) == pytest.approx([bill, bill - 1_000], abs=0.02)


@pytest.mark.parametrize("region", ["LONDON", "SCOTLAND"])
def test_a_year_that_starts_in_july(region):
    """#3823: core writes this period as year:2026-07, which isn't a date. The
    calendar year's inputs and April 2026 rates apply, so tax is the same. In
    England £3,486 on £30,000 less 20% of £2,000 is £3,086."""
    people = [
        {WAGES: 30_000},
        {WAGES: 30_000, AT_SOURCE: 2_000},
        {**SAVER, AT_SOURCE: 5_000},
    ]
    sim = simulate(2026, [[person] for person in people], region=region)
    calendar = np.asarray(sim.calculate("income_tax", 2026), dtype=float)
    july = np.asarray(sim.calculate("income_tax", "year:2026-07"), dtype=float)
    assert july == pytest.approx(calendar, abs=0.01)
    if region == "LONDON":
        assert july == pytest.approx([3_486, 3_086, 1_000], abs=0.01)
    net = np.asarray(sim.calculate("household_net_income", "year:2026-07"))
    assert np.isfinite(net).all()
    if region == "LONDON":
        assert net[1] == pytest.approx(23_403.72, abs=0.01)
