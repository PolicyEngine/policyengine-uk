"""Property tests for a Scottish taxpayer's tax_band and the Marriage
Allowance income conditions (#2350).

tax_band returns the highest band in which a person has taxable income. For a
Scottish taxpayer the liability charges income other than savings and
dividends at the Scottish rates (earned_income_tax and property_income_tax,
ITA 2007 s. 11A) and savings and dividends at the rest-of-UK savings and
dividend rates (savings_income_tax and dividend_income_tax, ss. 11D(6) and
13(5)). These tests read the band off that liability: they raise the rates of
one band at a time by RISE and see which bands' rates each person pays.

These tests use single adults, so the model grants them no Marriage
Allowance. We set the starting-rate amount, Personal Savings Allowance and
dividend allowance to zero, so the model taxes every taxable pound at a band's
positive rate, and for every single Scottish taxpayer:

- a person in a band pays tax at that band's rates on some income and at no
  higher band's rates, and a person with no band pays no tax;
- the Marriage Allowance income conditions hold exactly when the person pays
  nothing at the higher or additional rates (s. 55B(2)(b)).

With the baseline nil-rate amounts, the model keeps nil-rate income in its
underlying band, and no one pays tax at the higher or additional rates above
their band.

The Marriage Allowance income conditions do not read the band. With the
baseline nil-rate amounts and with reformed limits and amounts, for every
single person in England and Scotland, they hold exactly when
the liability charges no income at a rate s. 55B(2)(b) forbids and, with the
dividend allowance removed (s. 55B(2)(ba)), none at the dividend upper or
additional rate. Removing the allowance works the whole liability again, the
share of the Personal Allowance set against dividends included: s. 55B(2)(ba)
omits s. 13A alone, so s. 25(2) still sets that share. So savings at the savings nil rate or the starting rate for
savings never stop the allowance. The reforms start the dividend upper rate at
the basic rate limit, where Parliament starts it (s. 13(2)), and hold the
starting rate limit for savings at or below the basic rate limit. In that
range the model's savings liability places the savings nil rate where
Parliament does (s. 12A).

Before #2350 the band compared all taxable income with the Scottish limits.
Against that formula, which ran from 2019-20, the band never rises, except
from STARTER to BASIC where savings or dividends sit below the Scottish
starter limit: they sit in the rest-of-UK basic band (where the model charges
the starting rate for savings, the dividend nil rate or the dividend ordinary
rate), not at the Scottish starter rate.
"""

from contextlib import contextmanager

import numpy as np
import pytest
from hypothesis import HealthCheck, example, given, settings
from hypothesis import strategies as st

from policyengine_uk import Simulation

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")

# Whole-pound limits and allowances, with Scottish schedules of three (2017-18),
# five (2018-19 to 2023-24) and six rates (from 2024-25).
YEARS = list(range(2017, 2027))
PEOPLE = 16
# Raising a band's rates by 100 percentage points measures the income the
# model taxes at those rates. These inputs use whole pounds, and the model
# rounds the tapered personal allowance up to a pound. SOME allows for float32
# rounding.
RISE = 1.0
SOME = 0.25
BANDS = ["NONE", "STARTER", "BASIC", "INTERMEDIATE", "HIGHER", "ADDITIONAL"]
RANK = {band: rank for rank, band in enumerate(BANDS)}
SCOTTISH = "gov.hmrc.income_tax.rates.scotland.rates[{}].rate"
UK = "gov.hmrc.income_tax.rates.uk[{}].rate"
SAVINGS = "gov.hmrc.income_tax.rates.savings.{}"
DIVIDENDS = "gov.hmrc.income_tax.rates.dividends[{}].rate"
# The rates charged in each band: the Scottish rates on non-savings income,
# the savings rates and the dividend rates. ADDITIONAL covers the Scottish
# advanced and top rates.
BAND_RATES = {
    "STARTER": [SCOTTISH.format(0)],
    "BASIC": [SCOTTISH.format(1), SAVINGS.format("basic"), DIVIDENDS.format(0)],
    "INTERMEDIATE": [SCOTTISH.format(2)],
    "HIGHER": [SCOTTISH.format(3), SAVINGS.format("higher"), DIVIDENDS.format(1)],
    "ADDITIONAL": [
        SCOTTISH.format(4),
        SCOTTISH.format(5),
        SAVINGS.format("additional"),
        DIVIDENDS.format(2),
        DIVIDENDS.format(3),
    ],
}
# The starting rate for savings, the Personal Savings Allowance and the
# dividend allowance.
NIL_RATE_AMOUNTS = [
    "gov.hmrc.income_tax.rates.savings_starter_rate.allowance",
    "gov.hmrc.income_tax.allowances.personal_savings_allowance.basic",
    "gov.hmrc.income_tax.allowances.personal_savings_allowance.higher",
    "gov.hmrc.income_tax.allowances.personal_savings_allowance.additional",
    "gov.hmrc.income_tax.allowances.dividend_allowance",
]
LIABILITY = [
    "earned_income_tax",
    "property_income_tax",
    "savings_income_tax",
    "dividend_income_tax",
]
INCOMES = [
    "employment_income",
    "property_income",
    "savings_interest_income",
    "dividend_income",
    "gift_aid",
]

pounds = st.integers(min_value=0, max_value=60_000)
# Pay at the 2025-26 Scottish and rest-of-UK limits, the taper and the top.
pay = st.one_of(
    st.integers(min_value=0, max_value=160_000),
    st.sampled_from([12_570, 15_397, 27_491, 43_662, 50_270, 75_000, 100_001]),
)
person = st.tuples(
    pay,
    st.one_of(st.just(0), pounds),  # property income
    st.one_of(st.just(0), pounds),  # savings interest
    st.one_of(st.just(0), pounds),  # dividends
    # Gift Aid in multiples of £4 grosses up to whole pounds at 20%.
    st.one_of(
        st.just(0), st.integers(min_value=0, max_value=1_000).map(lambda n: 4 * n)
    ),
)
people = st.lists(person, min_size=PEOPLE, max_size=PEOPLE)
year = st.sampled_from(YEARS)

# The issue's cases, 2025-26: pay and dividends of 40,000 and 5,000, 60,000 and
# 20,000, and 30,000 and 25,000; the same with savings; both limits at once.
ISSUE = [
    (40_000, 0, 0, 5_000, 0),
    (60_000, 0, 0, 20_000, 0),
    (30_000, 0, 0, 25_000, 0),
    (40_000, 0, 5_000, 0, 0),
    (60_000, 0, 20_000, 0, 0),
    (30_000, 0, 25_000, 0, 0),
    (43_662, 0, 0, 6_608, 0),
    (5_000, 0, 1_000, 1_000, 0),
]
ISSUE += [(0, 0, 0, 0, 0)] * (PEOPLE - len(ISSUE))


def situation():
    return {
        "people": {f"person_{i}": {"age": {YEARS[0]: 40}} for i in range(PEOPLE)},
        "benunits": {
            f"benunit_{i}": {"members": [f"person_{i}"]} for i in range(PEOPLE)
        },
        "households": {
            f"household_{i}": {
                "members": [f"person_{i}"],
                "country": {year: "SCOTLAND" for year in YEARS},
            }
            for i in range(PEOPLE)
        },
    }


@pytest.fixture(scope="module")
def sim():
    return Simulation(situation=situation())


def set_people(sim, drawn, period):
    for variable, values in zip(INCOMES, zip(*drawn)):
        sim.set_input(variable, period, np.array(values, dtype=float))
    sim.reset_calculations()


def set_law(sim, period, values):
    """Set parameter values for the year on the simulation's own system."""
    parameters = sim.tax_benefit_system.parameters
    for path, value in values.items():
        parameters.get_child(path).update(period=str(period), value=value)
    sim.tax_benefit_system.reset_parameter_caches()
    sim.reset_calculations()


@contextmanager
def law(sim, period, values):
    parameters = sim.tax_benefit_system.parameters
    before = {path: parameters.get_child(path)(str(period)) for path in values}
    set_law(sim, period, values)
    try:
        yield
    finally:
        set_law(sim, period, before)


def liability(sim, period):
    return sum(sim.calculate(v, period).astype(float) for v in LIABILITY)


def charged_at(sim, period, paths, changes=None):
    """The income charged at these rates, holding deduction shares.

    ``changes`` are parameter values that apply while it is measured. The
    deduction shares are the ones the model gives without them.
    """
    allocation = {
        name: sim.calculate(name, period).copy()
        for name in (
            "received_allowances_savings_income",
            "received_allowances_dividend_income",
        )
    }
    # A rate probe must keep its tax base, rather than reallocate allowances
    # in response to the large rate increase used to measure that base, or to
    # the changes.
    probe = sim.clone(clone_tax_benefit_system=True)
    for name, values in allocation.items():
        probe.set_input(name, period, values)
    probe.reset_calculations()

    if changes:
        set_law(probe, period, changes)
    parameters = probe.tax_benefit_system.parameters
    before = liability(probe, period)
    rates = {path: parameters.get_child(path)(str(period)) for path in paths}
    # Skip Scottish rates that Parliament had not set that year.
    raised = {path: rate + RISE for path, rate in rates.items() if rate is not None}
    with law(probe, period, raised):
        return (liability(probe, period) - before) / RISE


def charged(sim, period, bands):
    """The income charged at each band's rates."""
    return {band: charged_at(sim, period, BAND_RATES[band]) for band in bands}


def band_of(sim, period):
    return np.asarray(sim.calculate("tax_band", period), dtype=str)


SETTINGS = settings(
    max_examples=8,
    deadline=None,
    suppress_health_check=[HealthCheck.too_slow],
)


@SETTINGS
@given(people, year)
@example(ISSUE, 2025)
def test_band_is_the_highest_rate_charged_without_nil_rates(sim, drawn, period):
    set_people(sim, drawn, period)
    with law(sim, period, {path: 0 for path in NIL_RATE_AMOUNTS}):
        band = band_of(sim, period)
        meets = np.asarray(
            sim.calculate("meets_marriage_allowance_income_conditions", period)
        )
        income_at = charged(sim, period, BAND_RATES)
    for i, b in enumerate(band):
        case = f"{drawn[i]} in {period}: {b}, {[income_at[x][i] for x in income_at]}"
        if b == "NONE":
            assert all(abs(income_at[x][i]) < SOME for x in income_at), case
            continue
        assert income_at[b][i] > SOME, case
        for above in BANDS[RANK[b] + 1 :]:
            assert abs(income_at[above][i]) < SOME, case
    above_intermediate = (income_at["HIGHER"] > SOME) | (income_at["ADDITIONAL"] > SOME)
    np.testing.assert_array_equal(meets, ~above_intermediate, err_msg=str(drawn))


@SETTINGS
@given(people, year)
@example(ISSUE, 2025)
def test_no_one_pays_higher_rates_above_their_band(sim, drawn, period):
    set_people(sim, drawn, period)
    band = band_of(sim, period)
    tax = liability(sim, period)
    # Counts by marginal rate use these bands.
    income_at = charged(sim, period, ["HIGHER", "ADDITIONAL"])
    for i, b in enumerate(band):
        case = f"{drawn[i]} in {period}: {b}, {[income_at[x][i] for x in income_at]}"
        if b == "NONE":
            assert abs(tax[i]) < SOME, case
        for above in income_at:
            if RANK[above] > RANK[b]:
                assert abs(income_at[above][i]) < SOME, case


def band_before_2350(sim, period):
    """tax_band's Scottish formula from 2019-20 before #2350: all taxable
    income against the Scottish limits, the next band from each limit on."""
    scale = sim.tax_benefit_system.parameters(
        str(period)
    ).gov.hmrc.income_tax.rates.scotland.rates
    income = sim.calculate("net_income", period) - sim.calculate("allowances", period)
    gift = sim.calculate("gift_aid_grossed_up", period)
    return np.select(
        [
            income < threshold + (gift if index >= 2 else 0)
            for index, threshold in enumerate(scale.thresholds[:5])
        ],
        BANDS[:5],
        default="ADDITIONAL",
    )


@SETTINGS
@given(people, st.sampled_from(YEARS[2:]))
@example(ISSUE, 2025)
def test_band_never_rises_except_from_starter_to_basic(sim, drawn, period):
    set_people(sim, drawn, period)
    band = band_of(sim, period)
    before = band_before_2350(sim, period)
    taxable = sim.calculate("net_income", period) - sim.calculate("allowances", period)
    non_savings = sim.calculate("non_savings_income_after_allowances", period)
    starter_limit = sim.tax_benefit_system.parameters(
        str(period)
    ).gov.hmrc.income_tax.rates.scotland.rates.thresholds[1]
    for i in range(PEOPLE):
        if RANK[band[i]] <= RANK[before[i]]:
            continue
        # Savings or dividends below the starter limit sit in the basic band.
        case = f"{drawn[i]} in {period}: {before[i]} to {band[i]}"
        assert (before[i], band[i]) == ("STARTER", "BASIC"), case
        assert non_savings[i] < taxable[i] < starter_limit, case


def test_savings_allowance_does_not_read_the_band():
    # Parliament sets the Personal Savings Allowance on the rest-of-UK bands
    # for everyone (ITA 2007 s. 12B(8)), so savings_allowance (#2347) never
    # reads tax_band: forcing the band changes nothing.
    sim = Simulation(situation=situation())
    set_people(sim, ISSUE, 2025)
    allowance = sim.calculate("savings_allowance", 2025)
    np.testing.assert_array_equal(allowance[:6], [1_000, 500, 500, 1_000, 500, 500])
    for band in BANDS:
        sim.set_input("tax_band", 2025, np.array([band] * PEOPLE))
        sim.reset_calculations()
        np.testing.assert_array_equal(
            sim.calculate("savings_allowance", 2025), allowance
        )


# The Marriage Allowance income conditions against the liability, with the
# baseline nil-rate amounts and with reformed limits and amounts: people
# alternate between Scotland and England, from 2016-17, the first year of the
# savings and dividend nil rates.
MA_YEARS = list(range(2016, 2027))
MA_COUNTRIES = ["SCOTLAND", "ENGLAND"]
DIVIDEND_UPPER = [DIVIDENDS.format(i) for i in (1, 2, 3)]
# The rates Parliament forbids in s. 55B(2)(b): the Scottish higher, advanced
# and top rates, the higher and additional rates, and the savings and dividend
# rates above basic. Each person pays at most one of the Scottish and
# rest-of-UK schedules on non-savings income.
FORBIDDEN = (
    [SCOTTISH.format(i) for i in (3, 4, 5)]
    + [UK.format(i) for i in (1, 2, 3)]
    + [SAVINGS.format("higher"), SAVINGS.format("additional")]
    + DIVIDEND_UPPER
)
DIVIDEND_ALLOWANCE = "gov.hmrc.income_tax.allowances.dividend_allowance"
BASIC_RATE_LIMIT = "gov.hmrc.income_tax.rates.uk[1].threshold"
DIVIDEND_UPPER_START = "gov.hmrc.income_tax.rates.dividends[1].threshold"
STARTING_RATE_LIMIT = "gov.hmrc.income_tax.rates.savings_starter_rate.allowance"
# Rate limits and nil-rate amounts a reform might change, each drawn or left
# at the law in force.
LIMITS = {
    "gov.hmrc.income_tax.rates.scotland.rates[3].threshold": st.integers(
        20_000, 50_000
    ),
    BASIC_RATE_LIMIT: st.integers(25_000, 50_000),
    STARTING_RATE_LIMIT: st.integers(0, 60_000),
    "gov.hmrc.income_tax.allowances.personal_savings_allowance.basic": st.integers(
        0, 10_000
    ),
    "gov.hmrc.income_tax.allowances.personal_savings_allowance.higher": st.integers(
        0, 10_000
    ),
    DIVIDEND_ALLOWANCE: st.integers(0, 10_000),
}
limits = st.fixed_dictionaries({}, optional=LIMITS)

# The Scottish witness from the #2350 review: pay that leaves 37,700 of
# taxable income and 1 of interest, under a Scottish higher rate moved to
# 37,702. Then, in England, 500 of interest above 37,500 of taxable pay, all
# covered by the higher-rate Personal Savings Allowance, and pay at the basic
# rate limit.
NIL_RATE = [(0, 0, 0, 0, 0)] * PEOPLE
NIL_RATE[0] = (50_270, 0, 1, 0, 0)
NIL_RATE[1] = (50_070, 0, 500, 0, 0)
NIL_RATE[3] = (50_270, 0, 0, 0, 0)
WITNESS_LIMITS = {"gov.hmrc.income_tax.rates.scotland.rates[3].threshold": 37_702}
# Scottish pay in 2017-18 that takes the whole personal allowance, with £779 of
# dividends above the basic rate limit that only the dividend allowance covers.
# Without that allowance the least tax would come from setting £779 of the
# personal allowance against the dividends.
DIVIDENDS_ABOVE_LIMIT = [(0, 0, 0, 0, 0)] * PEOPLE
DIVIDENDS_ABOVE_LIMIT[0] = (50_270, 0, 0, 779, 0)
DIVIDENDS_ABOVE_LIMIT_LIMITS = {
    "gov.hmrc.income_tax.rates.scotland.rates[3].threshold": 39_732
}

# Two draws in which the dividend nil rate changes the share of the Personal
# Allowance set against dividends (#2915). In each, a Scottish taxpayer's pay
# above the basic rate limit still bears the 21% intermediate rate, because the
# reform starts the Scottish higher rate further up.
#
# 2019-20: pay of 50,270 and dividends of 917, with the basic rate limit at
# 31,138, the Scottish higher rate from 42,661 and a dividend allowance of
# 2,458. The nil rate covers all the dividends, so the whole 12,500 allowance
# comes off pay. Without the nil rate, 917 of it saves 32.5% on dividends and
# costs 21% on pay, which leaves 38,687 of pay and no dividends.
DIVIDENDS_CLEARED_2019 = [(0, 0, 0, 0, 0)] * PEOPLE
DIVIDENDS_CLEARED_2019[0] = (50_270, 0, 0, 917, 0)
LIMITS_2019 = {
    BASIC_RATE_LIMIT: 31_138,
    "gov.hmrc.income_tax.rates.scotland.rates[3].threshold": 42_661,
    DIVIDEND_ALLOWANCE: 2_458,
    STARTING_RATE_LIMIT: 23_279,
    "gov.hmrc.income_tax.allowances.personal_savings_allowance.basic": 2_840,
    "gov.hmrc.income_tax.allowances.personal_savings_allowance.higher": 2_692,
}
# 2024-25: the ninth person has pay of 50,270, 7 of interest and 234 of
# dividends, with the Scottish higher rate from 48,621 and a dividend allowance
# of 453. Without the nil rate, 234 of the allowance saves 33.75% on dividends
# and costs 21% on pay, which leaves 37,934 of pay and no dividends.
DIVIDENDS_CLEARED_2024 = [
    (0, 0, 0, 0, 0),
    (2_391, 0, 0, 0, 0),
    (0, 0, 0, 0, 0),
    (0, 0, 0, 0, 0),
    (3_881, 0, 0, 0, 0),
    (2_387, 0, 0, 0, 0),
    (403, 0, 0, 0, 0),
    (0, 10_748, 542, 0, 0),
    (50_270, 0, 7, 234, 0),
    (6_494, 46_902, 32, 0, 0),
    (240, 0, 148, 14_603, 0),
    (969, 78, 0, 87, 2_844),
    (27_491, 0, 0, 309, 0),
    (7, 1_655, 547, 49_763, 0),
    (100_001, 0, 0, 0, 4),
    (15_397, 0, 0, 115, 2_472),
]
LIMITS_2024 = {
    "gov.hmrc.income_tax.allowances.personal_savings_allowance.basic": 296,
    DIVIDEND_ALLOWANCE: 453,
    "gov.hmrc.income_tax.rates.scotland.rates[3].threshold": 48_621,
    "gov.hmrc.income_tax.allowances.personal_savings_allowance.higher": 4_434,
}


@pytest.fixture(scope="module")
def mixed_sim():
    situation = {
        "people": {f"person_{i}": {"age": {MA_YEARS[0]: 40}} for i in range(PEOPLE)},
        "benunits": {
            f"benunit_{i}": {"members": [f"person_{i}"]} for i in range(PEOPLE)
        },
        "households": {
            f"household_{i}": {
                "members": [f"person_{i}"],
                "country": {
                    year: MA_COUNTRIES[i % len(MA_COUNTRIES)] for year in MA_YEARS
                },
            }
            for i in range(PEOPLE)
        },
    }
    return Simulation(situation=situation)


@SETTINGS
@given(people, st.sampled_from(MA_YEARS), limits)
@example(NIL_RATE, 2025, WITNESS_LIMITS)
@example(NIL_RATE, 2025, {})
@example(DIVIDENDS_CLEARED_2019, 2019, LIMITS_2019)
@example(DIVIDENDS_CLEARED_2024, 2024, LIMITS_2024)
@example(DIVIDENDS_ABOVE_LIMIT, 2017, DIVIDENDS_ABOVE_LIMIT_LIMITS)
def test_marriage_allowance_follows_the_liability_with_nil_rates(
    mixed_sim, drawn, period, changes
):
    sim = mixed_sim
    set_people(sim, drawn, period)
    parameters = sim.tax_benefit_system.parameters
    # Skip Scottish rates that Parliament had not set that year.
    changes = {
        path: value
        for path, value in changes.items()
        if parameters.get_child(path)(str(period)) is not None
    }
    basic_rate_limit = changes.get(
        BASIC_RATE_LIMIT, parameters.get_child(BASIC_RATE_LIMIT)(str(period))
    )
    # Parliament starts the dividend upper rate at the basic rate limit
    # (ss. 10(3) and 13(2)), so a reformed limit moves the model's dividend
    # scale too.
    changes[DIVIDEND_UPPER_START] = basic_rate_limit
    # The model's savings liability starts the savings nil rate where the
    # starting rate for savings ends. That matches where Parliament places it
    # (s. 12A) only while the starting rate limit stays at or below the basic
    # rate limit.
    if STARTING_RATE_LIMIT in changes:
        changes[STARTING_RATE_LIMIT] = min(
            changes[STARTING_RATE_LIMIT], basic_rate_limit
        )
    with law(sim, period, changes):
        meets = np.asarray(
            sim.calculate("meets_marriage_allowance_income_conditions", period)
        )
        forbidden = charged_at(sim, period, FORBIDDEN)
        # s. 55B(2)(ba): the whole liability again without s. 13A.
        with law(sim, period, {DIVIDEND_ALLOWANCE: 0}):
            dividends_above_basic = charged_at(sim, period, DIVIDEND_UPPER)
    np.testing.assert_array_equal(
        meets,
        (forbidden < SOME) & (dividends_above_basic < SOME),
        err_msg=f"{drawn} in {period} with {changes}",
    )


@pytest.mark.parametrize(
    "drawn, period, changes, person",
    [
        (DIVIDENDS_CLEARED_2019, 2019, LIMITS_2019, 0),
        (DIVIDENDS_CLEARED_2024, 2024, LIMITS_2024, 8),
    ],
    ids=["2019-20", "2024-25"],
)
def test_dividends_cleared_without_the_nil_rate_meet_the_dividend_test(
    mixed_sim, drawn, period, changes, person
):
    """The two draws above, with the answer worked by hand rather than read off
    the model's own liability."""
    set_people(mixed_sim, drawn, period)
    changes = changes | {
        DIVIDEND_UPPER_START: changes.get(BASIC_RATE_LIMIT, 37_700),
    }
    with law(mixed_sim, period, changes):
        meets = mixed_sim.calculate(
            "meets_marriage_allowance_income_conditions", period
        )
        # The person's own share still sets the whole allowance against pay.
        to_dividends = mixed_sim.calculate(
            "received_allowances_dividend_income", period
        )
    assert meets[person]
    assert to_dividends[person] == 0


def test_rate_probe_keeps_baseline_allowance_allocation(sim):
    """A £1 taxable dividend occupies BASIC even when a rate rise moves relief."""
    drawn = [
        (65_535, 0, 0, 0, 0),
        (215, 0, 0, 0, 0),
        (0, 0, 0, 0, 0),
        (0, 0, 0, 0, 0),
        (93_532, 0, 0, 0, 0),
        (0, 0, 0, 0, 0),
        (0, 0, 0, 0, 0),
        (0, 0, 0, 0, 0),
        (1, 0, 0, 0, 0),
        (50_270, 0, 0, 0, 2_248),
        (419, 532, 0, 8_066, 0),
        (75_000, 0, 1_855, 36_242, 0),
        (131_071, 1_597, 0, 58_433, 0),
        (10_659, 3_086, 0, 1, 0),
        (110_846, 0, 214, 0, 908),
        (16, 0, 787, 0, 3_064),
    ]
    period = 2024
    set_people(sim, drawn, period)
    with law(sim, period, {path: 0 for path in NIL_RATE_AMOUNTS}):
        parameters = sim.tax_benefit_system.parameters
        before_rates = {
            path: parameters.get_child(path)(str(period))
            for path in BAND_RATES["BASIC"]
        }
        allocation_names = (
            "received_allowances_savings_income",
            "received_allowances_dividend_income",
        )
        before_allocations = {
            name: sim.calculate(name, period).copy() for name in allocation_names
        }
        before_input_periods = {
            name: sim.get_holder(name).get_input_periods() for name in allocation_names
        }
        before_tax = liability(sim, period).copy()
        before_band = band_of(sim, period).copy()
        assert before_band[13] == "BASIC"

        probe = charged_at(sim, period, BAND_RATES["BASIC"])
        # Index 13 has £1 of taxable dividends: £1 * RISE / RISE = £1
        # when the baseline allowance allocation is held during the probe.
        assert probe[13] == pytest.approx(1, abs=0.01)

        np.testing.assert_array_equal(liability(sim, period), before_tax)
        np.testing.assert_array_equal(band_of(sim, period), before_band)
        for name in allocation_names:
            np.testing.assert_array_equal(
                sim.calculate(name, period), before_allocations[name]
            )
            assert (
                sim.get_holder(name).get_input_periods() == before_input_periods[name]
            )
        assert {
            path: parameters.get_child(path)(str(period))
            for path in BAND_RATES["BASIC"]
        } == before_rates


@pytest.mark.parametrize(
    "changes",
    [
        # An intermediate band added, and the higher band taken away.
        {"rates[2].threshold": 20_000, "rates[2].rate": 0.3},
        {"rates[3].rate": None},
    ],
)
def test_a_reform_cannot_add_or_remove_a_scottish_band_in_2016(mixed_sim, changes):
    # In 2016-17 the three Scottish rates applied within the UK limits.
    set_people(mixed_sim, NIL_RATE, 2016)
    changes = {
        f"gov.hmrc.income_tax.rates.scotland.{name}": value
        for name, value in changes.items()
    }
    with law(mixed_sim, 2016, changes):
        with pytest.raises(ValueError, match="not add or remove a Scottish band"):
            mixed_sim.calculate("income_tax", 2016)
