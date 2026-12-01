from types import SimpleNamespace as Node

from numpy.testing import assert_allclose, assert_array_equal
import numpy as np
import pandas as pd
import pytest
from policyengine_core.parameters import Parameter
from policyengine_core.periods import period

from policyengine_uk import Simulation
from policyengine_uk.utils import lha


def _row(year, brma, category, weekly, percentile, monthly=np.nan):
    return {
        "year": year,
        "brma": brma,
        "lha_category": category,
        "rate": weekly,
        "percentile_30": percentile,
        "uc_rate": monthly,
        "uc_percentile_30": monthly,
    }


def test_published_rates_keep_exact_years_and_choose_the_latest_available_cell():
    table = pd.DataFrame(
        [
            _row(2024, "WEST", "B", 140, 145),
            _row(2020, "EAST", "A", 80, 85),
            _row(2024, "EAST", "A", 90, 100),
            _row(2020, "WEST", "B", 120, 125),
            _row(2022, "EAST", "A", 82, 87),
        ]
    )
    rates = lha.PublishedRates(table)
    assert list(rates.brmas) == ["EAST", "WEST"]
    assert list(rates.years) == [2020, 2022, 2024]
    assert np.isnan(rates.at("rate", 2023)).all()
    assert rates.at("rate", 2022)[0, 0] == 82
    assert np.isnan(rates.at("rate", 2022)[1, 1])
    actual, years = rates.latest("rate", 2023)
    assert_array_equal(actual[[0, 1], [0, 1]], [82, 120])
    assert_array_equal(years[[0, 1], [0, 1]], [2022, 2020])
    early, _ = rates.latest("rate", 2019)
    assert_array_equal(early[[0, 1], [0, 1]], [80, 120])
    with pytest.raises(ValueError, match="Unknown LHA category"):
        lha.PublishedRates(table.assign(lha_category="unknown"))


@pytest.fixture
def toy_rates(monkeypatch):
    rows = [
        _row(2020, "EAST", "A", 42, 50),
        _row(2020, "EAST", "B", 70, 72, 300),
        _row(2022, "EAST", "A", 40, 50),
        _row(2024, "EAST", "A", 45, 65.005),
        _row(2024, "EAST", "B", 65, 50),
        _row(2024, "EAST", "C", 100, 120),
        _row(2024, "EAST", "D", 100, 90),
        _row(2024, "EAST", "E", 100, 98),
    ]
    rates = lha.PublishedRates(pd.DataFrame(rows))
    monkeypatch.setattr(lha, "published_rates", lambda: rates)


def test_march_minimum_uses_held_restatements_and_fills_missing_monthly_rates(
    toy_rates,
):
    # A held table revises the shared rate to £40. A monthly rate is £40 × 365 ÷ 84.
    assert_allclose(lha.march_2020_rates()[0, :2], [40, 70])
    assert_allclose(lha.march_2020_rates(universal_credit=True)[0, :2], [173.81, 300])


def test_determination_rounds_caps_and_preserves_the_smaller_category_rate(toy_rates):
    maxima = Node(children={category: lambda _: 90 for category in "ABCDE"})
    rules = Node(
        percentile=lambda _: 0.3, maximum=maxima, march_2020_minimum=lambda _: True
    )
    parameters = Node(
        gov=Node(indices=Node(private_rent_index=lambda _: 1), dwp=Node(LHA=rules))
    )
    adjustment = np.array([[-30, 0, 0, 0, 0]])
    percentiles, awards = lha.determination(parameters, 2024, adjustment=adjustment)
    assert_allclose(percentiles[0], [35.01, 50, 120, 90, 98])
    # The floor raises A and B after the category comparison. The cap binds for C to E.
    assert_allclose(awards[0], [40, 70, 90, 90, 90])
    rules.march_2020_minimum = lambda _: False
    _, awards = lha.determination(parameters, 2024)
    assert_allclose(awards[0], [65.01, 65.01, 90, 90, 90])


def test_freeze_anchor_uses_the_most_recent_unfrozen_instant():
    freeze = Parameter(
        "freeze",
        data={
            "values": {
                "2020-01-01": False,
                "2021-01-01": True,
                "2024-01-01": False,
                "2025-01-01": True,
                "2026-01-01": True,
            }
        },
    )
    # Northern Ireland's 2025 and 2026 modifications both retain January 2024.
    assert lha.find_freeze_anchor(freeze, "2026-01-01") == "2024-01-01"
    assert lha.find_freeze_anchor(freeze, "2024-01-01") is None
    assert lha.find_freeze_anchor(freeze, "2020-01-01") is None
    assert lha.find_freeze_anchor(freeze, "2019-12-31") is None


def test_northern_ireland_broad_rental_market_area_mask_aligns_with_rate_rows():
    rates = lha.published_rates()
    mask = lha.northern_ireland_brmas()
    assert mask.shape == (len(rates.brmas),)
    assert mask[rates.brmas.get_loc("BELFAST")]
    assert not mask[rates.brmas.get_loc("GUILDFORD")]


@pytest.mark.parametrize("monthly, expected", [(False, [70, 40]), (True, [300, 180])])
def test_benefit_unit_lookup_selects_the_requested_category_and_measure(
    monkeypatch, monthly, expected
):
    rows = (
        np.array([[40, 70, 80, 90, 100]])
        if not monthly
        else np.array([[180, 300, 340, 380, 420]])
    )
    year = period("2025")
    category_name = "LHA_category" if monthly else "housing_benefit_LHA_category"
    parameters = object()

    def table(received_parameters, received_year, uc):
        assert (received_parameters, received_year, uc) == (parameters, 2025, monthly)
        return {"brmas": pd.Index(["EAST"]), "rate": rows * 0, "percentile": rows}

    def decoded(names):
        return Node(decode_to_str=lambda: np.array(names))

    class Units:
        simulation = Node(tax_benefit_system=Node(parameters=parameters))
        members = Node(
            household=lambda name, _: decoded(["EAST", "EAST", "UNKNOWN", "EAST"])
        )

        def value_from_first_person(self, values):
            return values

        def __call__(self, name, requested_period):
            assert (name, requested_period) == (category_name, year)
            return decoded(["B", "A", "B", "UNKNOWN"])

    monkeypatch.setattr(lha, "lha_rates", table)
    assert_allclose(
        lha.benunit_lha(Units(), year, "percentile", monthly, category_name),
        [*expected, np.nan, np.nan],
    )


@pytest.fixture
def empty_published_rates():
    table = pd.DataFrame(
        columns=[
            "year",
            "brma",
            "lha_category",
            "rate",
            "percentile_30",
            "uc_rate",
            "uc_percentile_30",
        ]
    )
    return lha.PublishedRates(table)


def test_empty_published_table_has_no_rate_cells(empty_published_rates):
    rates = empty_published_rates
    assert rates.at("rate", 2025).shape == (0, 5)
    values, years = rates.latest("rate", 2025)
    assert values.shape == years.shape == (0, 5)
    assert years.dtype.kind == "i"


@pytest.mark.parametrize(
    "variable",
    [
        "BRMA_LHA_rate",
        "uncapped_BRMA_LHA_rate",
        "housing_benefit_LHA_rate",
        "uc_LHA_cap",
    ],
)
def test_public_lha_rates_are_missing_with_an_empty_table(
    monkeypatch, empty_published_rates, variable
):
    monkeypatch.setattr(lha, "published_rates", lambda: empty_published_rates)
    simulation = Simulation(
        situation={
            "people": {"adult": {"age": {"2025": 30}}},
            "households": {
                "home": {
                    "members": ["adult"],
                    "region": {"2025": "NORTHERN_IRELAND"},
                    "brma": {"2025": "BELFAST"},
                    "tenure_type": {"2025": "RENT_PRIVATELY"},
                    "rent": {"2025": 6_000},
                }
            },
        }
    )
    assert_array_equal(simulation.calculate(variable, "2025"), [np.nan])


@pytest.mark.parametrize("year", [2025, 2026])
def test_belfast_shared_rate_holds_the_january_2024_determination(year):
    from policyengine_uk.system import system

    # NIHE's 2025–26 weekly table and nidirect's 2026–27 monthly table.
    weekly = lha.lha_rates(system.parameters, year)
    monthly = lha.lha_rates(system.parameters, year, universal_credit=True)
    assert weekly["rate"][weekly["brmas"].get_loc("BELFAST"), 0] == pytest.approx(75.75)
    assert monthly["rate"][monthly["brmas"].get_loc("BELFAST"), 0] == pytest.approx(
        329.15
    )
