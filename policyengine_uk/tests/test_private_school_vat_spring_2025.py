"""Private school fees bear VAT from the spring term of 2025 (#3357).

Finance Act 2025 s. 49 applies s. 47 to education provided on or after
1 January 2025. A fiscal year's fees are taken as three equal terms.
"""

import numpy as np
import pytest

from policyengine_uk import Scenario, Simulation

FEES = "gov.simulation.private_school_vat.private_school_fees"
BASIS = "gov.simulation.private_school_vat.private_school_vat_basis"
EXEMPT = "gov.hmrc.vat.private_school_fees_exempt"
CONTRIB = "gov.contrib.labour.private_school_vat"


def school_vat(year, changes=None, trace=False, region="LONDON", dated=None):
    """A couple with two pupils, and a second family with one."""
    pupils = {
        name: {"age": {year: 10}, "attends_private_school": {year: True}}
        for name in ("a", "b", "c")
    }
    family = ["head", "partner", "a", "b"]
    simulation = Simulation(
        situation={
            "people": {
                **{n: {"age": {year: 40}} for n in ("head", "partner", "lodger")},
                "no_pupil": {"age": {year: 40}},
                **pupils,
            },
            "benunits": {
                "family": {"members": family},
                "second": {"members": ["lodger", "c"]},
                "other": {"members": ["no_pupil"]},
            },
            "households": {
                "shared": {
                    "members": [*family, "lodger", "c"],
                    "region": {year: region},
                },
                "other": {"members": ["no_pupil"]},
            },
        },
        scenario=Scenario(
            parameter_changes={
                FEES: {str(year): 15_000},
                BASIS: {str(year): 0.75},
                **{k: {str(year): v} for k, v in (changes or {}).items()},
                **(dated or {}),
            }
        ),
        trace=trace,
    )
    return [
        simulation.calculate(name, year).tolist()
        for name in ("private_school_vat", "private_school_vat_change")
    ]


# Each taxed term is 5,000 x 75% x 20% = 750 a pupil.
@pytest.mark.parametrize(
    "year, terms", [(2015, 0), (2023, 0), (2024, 1), (2025, 3), (2026, 3)]
)
def test_terms_taxed_each_year(year, terms):
    level, change = school_vat(year)
    assert level == pytest.approx([3 * 750 * terms, 0], abs=0.01)
    assert change == [0, 0]


@pytest.mark.parametrize("region", ["WALES", "SCOTLAND", "NORTHERN_IRELAND"])
def test_every_nation(region):
    assert school_vat(2024, region=region)[0] == pytest.approx([2_250, 0], abs=0.01)


def test_reforms_of_2024():
    level, change = school_vat(2024, {EXEMPT: True})
    assert level == [0, 0]
    assert change == pytest.approx([-2_250, 0], abs=0.01)
    level, change = school_vat(2024, {EXEMPT: False})
    assert level == pytest.approx([6_750, 0], abs=0.01)
    assert change == pytest.approx([4_500, 0], abs=0.01)
    # A 10% reform rate adds to the two exempt terms, not to the taxed one.
    level, _ = school_vat(2024, {CONTRIB: 0.1})
    assert level == pytest.approx([3 * (375 + 375 + 750), 0], abs=0.01)


def test_a_reform_of_one_year_covers_all_its_terms():
    assert school_vat(2025, {EXEMPT: True})[0] == [0, 0]
    assert school_vat(2023, {EXEMPT: False})[0] == pytest.approx([6_750, 0], abs=0.01)


RESTORED = "2025-01-01.2100-12-31"


@pytest.mark.parametrize(
    "dates, untaxed",
    [
        # Each form covers the fiscal years it covered before #3357. Spring 2025
        # is exempt only if the dates include it.
        ("2024", {2024}),
        ("2025", {2025}),
        ("2026", {2026}),
        ("2026-01-01.2026-12-31", {2026}),
        ("2025-01-01.2025-12-31", {2024, 2025}),
        (RESTORED, {2024, 2025, 2026}),
        ("2024-01-01.2024-12-31", set()),
    ],
)
def test_reforms_given_by_dates_cover_whole_fiscal_years(dates, untaxed):
    changes = {EXEMPT: {dates: True}}
    for year, terms in ((2024, 1), (2025, 3), (2026, 3)):
        level, change = school_vat(year, dated=changes)
        owed = 0 if year in untaxed else 3 * 750 * terms
        assert level == pytest.approx([owed, 0], abs=0.01)
        assert change == pytest.approx([owed - 3 * 750 * terms, 0], abs=0.01)


@pytest.mark.parametrize("year, value, taxed", [(2026, True, 0), (2024, False, 1)])
def test_a_reform_dict_keyed_by_new_years_day_sets_the_whole_year(year, value, taxed):
    simulation = Simulation(
        situation={
            "people": {
                "head": {"age": {year: 40}},
                "a": {"age": {year: 10}, "attends_private_school": {year: True}},
            },
            "benunits": {"family": {"members": ["head", "a"]}},
            "households": {"home": {"members": ["head", "a"]}},
        },
        reform={
            FEES: {str(year): 15_000},
            BASIS: {str(year): 0.75},
            EXEMPT: {f"{year}-01-01": value},
        },
    )
    vat = simulation.calculate("private_school_vat", year)
    assert vat == pytest.approx([2_250 * taxed], abs=0.01)


def test_a_traced_simulation_agrees():
    np.testing.assert_array_equal(school_vat(2024, trace=True), school_vat(2024))
