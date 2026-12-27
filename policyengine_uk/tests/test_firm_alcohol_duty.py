"""Alcohol duty paid by the firm (Finance (No. 2) Act 2023 Part 2).

``firm_alcohol_duty`` reads the household duty's rate schedule,
``gov.hmrc.alcohol_duty.rates``, so a reform to a shared rate moves household
``alcohol_duty`` and the firm duty together, while a reform to the small
producer relief tables, which only the firm duty reads, moves the firm duty
alone. Every input defaults to 0 (or false), so with none supplied the duty
is 0.
"""

from datetime import date

import numpy as np
import pytest

from policyengine_uk import CountryTaxBenefitSystem, Simulation
from policyengine_uk.variables.gov.hmrc.alcohol_duty.firm_alcohol_duty import (
    CATEGORIES,
)

YEAR = 2026
ALWAYS = "2020-01-01.2035-12-31"
# The dates Schedule 9 was enacted and substituted on.
TABLE_DATES = ("2023-08-01", "2025-02-01", "2026-02-01")
KINDS = ("non_draught", "draught")
INPUTS = [
    f"firm_alcohol_lpa_{category}{suffix}"
    for category in CATEGORIES
    for suffix in ("", "_draught")
] + [
    "firm_alcohol_lpa_8_5_to_22",
    "firm_alcohol_lpa_above_22",
    "firm_alcohol_wine_easement_litres",
    "firm_alcohol_wine_easement_lpa",
    "firm_alcohol_small_producer",
    "firm_alcohol_production_hectolitres",
]
BEER_TABLE = (
    "gov.hmrc.alcohol_duty.small_producer_relief.discount.non_draught.beer_3_5_to_8_5"
)


@pytest.fixture(scope="module")
def system():
    return CountryTaxBenefitSystem()


def duty(firms, year=YEAR, reform=None):
    simulation = Simulation(situation={"firms": firms}, reform=reform)
    return np.asarray(simulation.calculate("firm_alcohol_duty", year), dtype=float)


# Defaults


def test_every_input_is_a_hidden_firm_input_with_an_inert_default(system):
    for name in INPUTS:
        variable = system.variables[name]
        assert variable.entity.key == "firm", name
        assert variable.hidden_input, name
        assert not variable.formulas and not variable.adds, name
        assert not variable.default_value, name


@pytest.mark.parametrize("year", [2024, 2025, 2026])
def test_no_inputs_give_no_duty(year):
    firms = {
        "company": {"firm_taxable_trading_profit": {year: 1_000_000}},
        "producer_without_quantities": {
            "firm_alcohol_small_producer": {year: True},
            "firm_alcohol_production_hectolitres": {year: 100},
        },
    }
    assert duty(firms, year).tolist() == [0, 0]


# Schedule 9 tables


def tables(system, date):
    relief = system.parameters(date).gov.hmrc.alcohol_duty.small_producer_relief
    for kind in KINDS:
        for category in CATEGORIES:
            yield kind, category, relief.discount[kind][category]


@pytest.mark.parametrize("date", TABLE_DATES)
def test_each_table_has_seven_bands_with_one_set_of_start_thresholds(system, date):
    for kind, category, table in tables(system, date):
        thresholds = table.marginal.thresholds
        assert len(thresholds) == 7, (kind, category)
        assert thresholds == table.cumulative.thresholds, (kind, category)
        assert thresholds[0] == 0 and thresholds == sorted(thresholds)


@pytest.mark.parametrize("date", TABLE_DATES)
def test_cumulative_discount_is_the_running_sum_to_rounding(system, date):
    """Each band's C is the sum of M x width over the bands below it. The
    2025 and 2026 tables print M rounded to the penny, so C may differ from
    the sum of printed M by up to half a penny times the hectolitres below
    the band (its start threshold), plus half a penny of its own rounding."""
    for kind, category, table in tables(system, date):
        thresholds = table.marginal.thresholds
        marginal = table.marginal.amounts
        cumulative = table.cumulative.amounts
        assert cumulative[0] == 0, (kind, category)
        running = 0
        for band in range(1, 7):
            running += marginal[band - 1] * (thresholds[band] - thresholds[band - 1])
            tolerance = 0.005 * thresholds[band] + 0.005
            assert cumulative[band] == pytest.approx(running, abs=tolerance), (
                kind,
                category,
                band + 1,
            )


@pytest.mark.parametrize("date", TABLE_DATES)
def test_band_one_discount_does_not_exceed_the_mapped_rate(system, date):
    """Each table's first marginal discount is at most the rate its category
    maps to, and equals it where the Act relieves the whole rate."""
    rates = system.parameters.gov.hmrc.alcohol_duty.rates
    for kind, category, table in tables(system, date):
        key = CATEGORIES[category][KINDS.index(kind)]
        assert table.marginal.amounts[0] <= rates.children[key](date) + 1e-9, (
            kind,
            category,
        )


PRODUCER_OF_5 = {
    "firm_alcohol_lpa_beer_3_5_to_8_5": 1_000,
    "firm_alcohol_small_producer": True,
    "firm_alcohol_production_hectolitres": 5,
}


def producer(year, **inputs):
    return {"producer": {name: {year: value} for name, value in inputs.items()}}


def test_each_segment_pairs_its_rate_with_the_table_in_force_with_it():
    """Sch. 7, 8 and 9 are substituted together from 1 February (FA 2025
    s.63(6), FA 2026 s.89(6)). A producer of 5 hectolitres of beer gets band
    1 of the table in force with each segment's rate: 18.91 with 21.01, 19.94
    with 21.78 and 20.67 with 22.58. 2024-25 and 2025-26 split 301 / 64 days
    at 1 February."""
    expected = {
        # 1,000 x (2.10 x 301 + 1.84 x 64) / 365.
        2024: 2_054.41,
        # 1,000 x (1.84 x 301 + 1.91 x 64) / 365.
        2025: 1_852.27,
        # 1,000 x 1.91.
        2026: 1_910,
    }
    for year, amount in expected.items():
        assert duty(producer(year, **PRODUCER_OF_5), year) == pytest.approx(
            [amount], abs=0.01
        ), year


def test_a_table_change_alone_opens_a_segment():
    """A dated reform to a Sch. 9 table from 1 November 2026, with no rate
    change on that date, applies from that day: 209 of 2026-27's 365 days at
    band 1 discount 20.67 and 156 at 10."""
    start = date(2026, 11, 1)
    before = (start - date(2026, 4, 6)).days
    after = (date(2027, 4, 6) - start).days
    assert (before, after) == (209, 156)
    reform = {f"{BEER_TABLE}.marginal[0].amount": {"2026-11-01.2035-12-31": 10}}
    expected = 1_000 * ((22.58 - 20.67) * before + (22.58 - 10) * after) / 365
    result = duty(producer(YEAR, **PRODUCER_OF_5), YEAR, reform)
    assert result == pytest.approx([expected], abs=0.01)


def test_the_tables_keep_their_statutory_dates(system):
    """Every Sch. 9 leaf keeps its 1 August and 1 February dates through
    fiscal-year processing, so it segments the year with the rates."""
    for kind, category, _ in tables(system, TABLE_DATES[0]):
        node = system.parameters.gov.hmrc.alcohol_duty.small_producer_relief
        table = node.discount.children[kind].children[category]
        for column in ("marginal", "cumulative"):
            for bracket in table.children[column].brackets:
                for leaf in (bracket.threshold, bracket.amount):
                    assert leaf.metadata.get("preserve_calendar_dates"), leaf.name
                    dates = {value.instant_str for value in leaf.values_list}
                    assert dates <= {"2015-01-01", *TABLE_DATES}, leaf.name


# Reforms


def household_and_firm(reform=None):
    """A household that buys 100 litres of 5% beer and a firm that releases
    1,000 litres of alcohol in beer as a small producer of 5 hectolitres."""
    simulation = Simulation(
        situation={
            "people": {"adult": {"age": {YEAR: 40}}},
            "benunits": {"benunit": {"members": ["adult"]}},
            "households": {
                "household": {
                    "members": ["adult"],
                    "beer_litres": {YEAR: 100},
                    "beer_abv": {YEAR: 0.05},
                }
            },
            "firms": {
                "brewer": {
                    "firm_alcohol_lpa_beer_3_5_to_8_5": {YEAR: 1_000},
                    "firm_alcohol_small_producer": {YEAR: True},
                    "firm_alcohol_production_hectolitres": {YEAR: 5},
                }
            },
        },
        reform=reform,
    )
    return (
        float(simulation.calculate("alcohol_duty", YEAR)[0]),
        float(simulation.calculate("firm_alcohol_duty", YEAR)[0]),
    )


def test_baseline_household_and_firm_duty():
    household, firm = household_and_firm()
    # 100 x 5% x 22.58; 1,000 x (22.58 - 20.67).
    assert household == pytest.approx(112.9, abs=0.01)
    assert firm == pytest.approx(1_910, abs=0.01)


def test_a_shared_rate_reform_moves_household_and_firm_duty():
    household, firm = household_and_firm(
        {"gov.hmrc.alcohol_duty.rates.beer": {"2026": 30}}
    )
    # 100 x 5% x 30; 1,000 x (30 - 20.67).
    assert household == pytest.approx(150, abs=0.01)
    assert firm == pytest.approx(9_330, abs=0.01)


def test_a_small_producer_relief_reform_moves_only_the_firm_duty():
    reform = {f"{BEER_TABLE}.marginal[0].amount": {ALWAYS: 10}}
    household, firm = household_and_firm(reform)
    assert household == pytest.approx(112.9, abs=0.01)
    # 1,000 x (22.58 - 10).
    assert firm == pytest.approx(12_580, abs=0.01)


def test_a_small_production_limit_reform_moves_only_the_firm_duty():
    reform = {
        "gov.hmrc.alcohol_duty.small_producer_relief.small_production_limit": {
            ALWAYS: 4
        }
    }
    household, firm = household_and_firm(reform)
    assert household == pytest.approx(112.9, abs=0.01)
    # 5 hectolitres is above a limit of 4, so no relief: 1,000 x 22.58.
    assert firm == pytest.approx(22_580, abs=0.01)


# Tracing


def test_a_traced_simulation_gives_the_same_duty():
    """The rate schedule reaches the segmenter as a tracing view when tracing
    is on; the result must not change. 2025-26 splits on 1 February 2026."""
    firms = {
        "brewer": {
            "firm_alcohol_lpa_beer_3_5_to_8_5": {2025: 1_000},
            "firm_alcohol_lpa_cider_3_5_to_8_5_draught": {2025: 500},
            "firm_alcohol_small_producer": {2025: True},
            "firm_alcohol_production_hectolitres": {2025: 100},
        },
        "distiller": {"firm_alcohol_lpa_above_22": {2025: 2_000}},
    }
    plain = Simulation(situation={"firms": firms}).calculate("firm_alcohol_duty", 2025)
    traced = Simulation(situation={"firms": firms}, trace=True).calculate(
        "firm_alcohol_duty", 2025
    )
    assert (plain > 0).all()
    assert list(traced) == list(plain)


# The two wine easement inputs


WINE = {
    "both": {"litres": 10_000, "lpa": 1_300},
    "litres_alone": {"litres": 10_000},
    "lpa_alone": {"lpa": 1_300},
    "neither": {},
}


def winery(year, case):
    inputs = WINE[case]
    return {
        "winery": {
            f"firm_alcohol_wine_easement_{name}": {year: value}
            for name, value in inputs.items()
        }
    }


@pytest.mark.parametrize(
    "year, case",
    [
        # 2024-25 charges both: litres to 31 January 2025, alcohol after it.
        (2024, "litres_alone"),
        (2024, "lpa_alone"),
        # From 2025-26 only the litres of alcohol are charged.
        (2025, "litres_alone"),
        (2026, "litres_alone"),
    ],
)
def test_one_wine_input_without_the_one_charged_raises(year, case):
    """10,000 litres of 13% wine owe £36,111.93 in 2024-25 with both inputs,
    but £6,733.50 with the litres of alcohol alone and £0 with the litres of
    product alone in 2025-26. Supplying one without the other where the
    missing one is charged raises."""
    with pytest.raises(ValueError, match=f"{year}-{str(year + 1)[2:]}: 1 firm"):
        duty(winery(year, case), year)


@pytest.mark.parametrize(
    "year, case",
    [
        (2024, "both"),
        (2024, "neither"),
        (2025, "both"),
        (2025, "neither"),
        # The litres of product are not charged from 2025-26.
        (2025, "lpa_alone"),
        (2026, "lpa_alone"),
    ],
)
def test_wine_inputs_that_cover_what_is_charged_do_not_raise(year, case):
    assert np.isfinite(duty(winery(year, case), year)).all()


def test_the_check_follows_a_reform_to_the_easement():
    """Extending the easement to 2025-26 makes that year charge the litres of
    product, so the litres of alcohol alone now raise."""
    reform = {"gov.hmrc.alcohol_duty.rates.wine_easement": {ALWAYS: True}}
    with pytest.raises(ValueError, match="2025-26: 1 firm"):
        duty(winery(2025, "lpa_alone"), 2025, reform)


def test_both_wine_inputs_give_the_duty_on_the_wine():
    """2024-25 splits 301 / 64 days at 1 February 2025: 10,000 x 12.5% x
    £28.50 for 301 days and 1,300 x £29.54 for 64 days."""
    expected = (10_000 * 0.125 * 28.50 * 301 + 1_300 * 29.54 * 64) / 365
    assert expected == pytest.approx(36_111.93, abs=0.01)
    assert duty(winery(2024, "both"), 2024) == pytest.approx([expected], abs=0.01)
