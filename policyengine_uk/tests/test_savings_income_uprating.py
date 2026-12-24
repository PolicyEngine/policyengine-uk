"""Savings income grows by the OBR's savings income forecast to 2025-26.

obr.savings_income is the "Savings income" row of the OBR's receipts table
"Self-employed income streams: growth rates" (percentage change on a year
earlier, pre-measures), fiscal year t-(t+1) stored at t-01-01, rounded to 4
decimals. Each year comes from the latest table that has it:

- 2024-2031: EFO October 2026, detailed forecast tables, receipts, Table 4.5
  (sha256 d115705716d77b11c190385d41cb1924f30080c9331a8a386c04d4e65a368e95);
- 2023: EFO March 2026, receipts Table 3.5 (sha256 f65b6cb7...766a28);
- 2022: EFO October 2024, receipts Table 3.5 (sha256 16d69c09...191991).

obr.per_capita.savings_income is that growth net of ons.population growth.
A dataset that declares the obr_savings_income_2022_2025 projection (an H5
root attribute, savings_income_projection.py) grows savings_interest_income,
non_cash_isa_cash_interest, other_investment_income and additive ISA interest
by the per-person series from 2022 to 2025 and by obr.per_capita.gdp in other
years: after 2025, and before 2022, where the OBR series has no source. A
dataset that declares nothing, as every dataset built before the declaration
existed, grows them by GDP per head in every year, as before.

An amount entered directly for one year and read in a later one grows by the
index of the per-person series (#1862). Outside the OBR's years, 2022 to 2031,
the series holds GDP per head growth.
"""

from copy import deepcopy
from types import SimpleNamespace

import h5py
import numpy as np
import pandas as pd
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from policyengine_core.data import Dataset

from policyengine_uk import Microsimulation, Simulation
from policyengine_uk.data.dataset_schema import UKMultiYearDataset, UKSingleYearDataset
from policyengine_uk.data.filter_dataset import filter_dataset
from policyengine_uk.data.savings_income_projection import (
    DEFAULT_SAVINGS_INCOME_PROJECTION,
    GDP_PER_HEAD,
    OBR_SAVINGS_INCOME_2022_2025,
    SAVINGS_INCOME_PROJECTION_KEY,
    core_dataset_savings_income_projection,
    read_savings_income_projection,
    write_savings_income_projection,
)
from policyengine_uk.data.economic_assumptions import (
    GDP_PER_HEAD_GROWTH,
    SAVINGS_INCOME_GROWTH,
    SAVINGS_INCOME_GROWTH_FIRST_YEAR,
    SAVINGS_INCOME_GROWTH_LAST_YEAR,
    _uprating_index_map,
    apply_single_year_uprating,
    extend_single_year_dataset,
    growth_rate,
)
from policyengine_uk.system import system

PARAMETERS = system.parameters
YOY = PARAMETERS.gov.economic_assumptions.yoy_growth
INDICES = PARAMETERS.gov.economic_assumptions.indices
LEGACY = {"version": 1, "representation": "legacy_gross", "projection": "legacy_gross"}
ADDITIVE = {"version": 1, "representation": "additive", "projection": "additive"}

# The OBR's "Savings income" growth, per cent, as the workbooks store it.
OBR_SAVINGS_INCOME_GROWTH = {
    2022: 50.358,  # EFO October 2024, Table 3.5 (shown to 3 decimals)
    2023: 129.854,  # EFO March 2026, Table 3.5 (shown to 3 decimals)
    2024: 34.96108270919673,  # EFO October 2026, Table 4.5, from here on
    2025: 0.6496896187592638,
    2026: 0.6683540761534434,
    2027: 6.138376573221471,
    2028: 5.1434341752103485,
    2029: 4.936559409911245,
    2030: 5.559480586702126,
    2031: 5.893489202164259,
}
SAVINGS_INPUTS = (
    "savings_interest_income",
    "non_cash_isa_cash_interest",
    "other_investment_income",
)


def at(parameter, year):
    return parameter(f"{year}-01-01")


@pytest.mark.parametrize("year", sorted(OBR_SAVINGS_INCOME_GROWTH))
def test_savings_income_is_the_obr_row(year):
    expected = round(OBR_SAVINGS_INCOME_GROWTH[year] / 100, 4)
    assert at(YOY.obr.savings_income, year) == pytest.approx(expected, abs=1e-12)


@pytest.mark.parametrize("year", sorted(OBR_SAVINGS_INCOME_GROWTH))
def test_per_capita_savings_income_divides_by_population(year):
    expected = round(
        (1 + at(YOY.obr.savings_income, year)) / (1 + at(YOY.ons.population, year)) - 1,
        4,
    )
    assert at(YOY.obr.per_capita.savings_income, year) == pytest.approx(
        expected, abs=1e-12
    )


@pytest.mark.parametrize("year", [2021, *range(2032, 2041)])
def test_per_capita_savings_income_follows_gdp_per_head_outside_the_obr_years(year):
    """Fails when obr.per_capita.gdp is revised without the copies of its 2021
    and 2032 growth in obr.per_capita.savings_income."""
    assert year not in OBR_SAVINGS_INCOME_GROWTH
    assert at(YOY.obr.per_capita.savings_income, year) == at(
        YOY.obr.per_capita.gdp, year
    )


def entered(year, amount):
    """One adult per input, each with ``amount`` entered for ``year`` only."""
    people = {
        name: {"age": {year: 45}, name: {year: amount}}
        for name in (*SAVINGS_INPUTS, "individual_savings_account_interest_income")
    }
    return Simulation(
        situation={
            "people": people,
            "benunits": {name: {"members": [name]} for name in people},
            "households": {name: {"members": [name]} for name in people},
        }
    )


@pytest.mark.parametrize(
    "start, end, expected",
    [
        # GDP per head before the OBR's table: 1,000 x 1.0892.
        (2020, 2021, 1_089.20),
        # 1,000 x 1.4880.
        (2021, 2022, 1_488.00),
        # 1,000 x 1.3366 x 1.0032 = 1,340.877.
        (2023, 2025, 1_340.88),
        # 1,000 x 1.0047 x 1.0600 = 1,064.982.
        (2025, 2027, 1_064.98),
        # The OBR's last year, then GDP per head: 1,000 x 1.0564 x 1.0332
        # = 1,091.472.
        (2030, 2032, 1_091.47),
        # GDP per head, not the OBR's 5.64% of 2031 held for good:
        # 1,000 x 1.0332 x 1.0332 = 1,067.502.
        (2032, 2034, 1_067.50),
    ],
)
def test_an_entered_amount_grows_by_the_per_person_series(start, end, expected):
    """Interest, ISA interest and other investment income entered for one year
    and read in a later one all grow by obr.per_capita.savings_income."""
    simulation = entered(start, 1_000)
    column = {
        "savings_interest_income": 0,
        "non_cash_isa_cash_interest": 1,
        "other_investment_income": 2,
        "individual_savings_account_interest_income": 3,
    }
    for name, person in column.items():
        assert simulation.calculate(name, start)[person] == 1_000, name
        # Index levels are rounded to 5 decimals.
        assert simulation.calculate(name, end)[person] == pytest.approx(
            expected, abs=0.03
        ), name


def test_an_amount_entered_for_the_later_year_is_not_grown():
    simulation = Simulation(
        situation={
            "people": {
                "adult": {
                    "age": {2025: 45},
                    "savings_interest_income": {2025: 1_000, 2026: 700},
                }
            },
            "benunits": {"benunit": {"members": ["adult"]}},
            "households": {"household": {"members": ["adult"]}},
        }
    )
    assert simulation.calculate("savings_interest_income", 2026).tolist() == [700]
    # 700 x 1.0600.
    assert simulation.calculate("savings_interest_income", 2027)[0] == pytest.approx(
        742, abs=0.02
    )


def test_aggregate_index_carries_2023_24_to_2025_26_on_the_obr_path():
    """The level a 2023-24 figure reaches by 2025-26, as the OBR has it."""
    obr = (1 + OBR_SAVINGS_INCOME_GROWTH[2024] / 100) * (
        1 + OBR_SAVINGS_INCOME_GROWTH[2025] / 100
    )
    index = INDICES.obr.savings_income
    assert obr == pytest.approx(1.358379, abs=1e-6)
    assert at(index, 2025) / at(index, 2023) == pytest.approx(obr, abs=1e-4)
    assert at(index, 2024) / at(index, 2023) == pytest.approx(1.3496, abs=1e-5)
    assert at(index, 2023) / at(index, 2022) == pytest.approx(2.2985, abs=1e-5)


def test_the_savings_window_runs_from_the_first_sourced_year_to_2025_26():
    assert (SAVINGS_INCOME_GROWTH_FIRST_YEAR, SAVINGS_INCOME_GROWTH_LAST_YEAR) == (
        min(OBR_SAVINGS_INCOME_GROWTH),
        2025,
    )


@pytest.mark.parametrize("rule", [OBR_SAVINGS_INCOME_2022_2025, GDP_PER_HEAD])
@pytest.mark.parametrize("year", range(2015, 2041))
def test_growth_rate_uses_gdp_per_head_outside_2022_23_to_2025_26(year, rule):
    series = (
        YOY.obr.per_capita.savings_income
        if rule == OBR_SAVINGS_INCOME_2022_2025 and 2022 <= year <= 2025
        else YOY.obr.per_capita.gdp
    )
    assert growth_rate(PARAMETERS, SAVINGS_INCOME_GROWTH, str(year), rule) == at(
        series, year
    )
    # Every other series uprating_indices.yaml maps reads its own values.
    others = set(_uprating_index_map()) - {SAVINGS_INCOME_GROWTH}
    assert {
        GDP_PER_HEAD_GROWTH,
        "gov.economic_assumptions.yoy_growth.ons.population",
    } <= (others)
    for name in sorted(others):
        assert growth_rate(PARAMETERS, name, str(year), rule) == PARAMETERS.get_child(
            name
        )(str(year))


@pytest.mark.parametrize("year", range(2015, 2041))
def test_growth_rate_defaults_to_gdp_per_head_in_every_year(year):
    assert DEFAULT_SAVINGS_INCOME_PROJECTION == GDP_PER_HEAD
    assert growth_rate(PARAMETERS, SAVINGS_INCOME_GROWTH, str(year)) == at(
        YOY.obr.per_capita.gdp, year
    )


def test_growth_rate_refuses_an_unknown_rule():
    with pytest.raises(ValueError, match="unknown rule"):
        growth_rate(PARAMETERS, SAVINGS_INCOME_GROWTH, "2024", "cpi")


def dataset(year, contract, people, rule=OBR_SAVINGS_INCOME_2022_2025):
    """One household per person, each holding every savings input, declaring
    ``rule`` (None declares nothing)."""
    n = len(people)
    person = pd.DataFrame(
        {
            "person_id": np.arange(1, n + 1),
            "person_benunit_id": np.arange(1, n + 1),
            "person_household_id": np.arange(1, n + 1),
            "age": [45] * n,
            "employment_income": [30_000.0] * n,
            **{
                name: [float(amounts[name]) for amounts in people]
                for name in (
                    *SAVINGS_INPUTS,
                    "individual_savings_account_interest_income",
                )
            },
        }
    )
    return UKSingleYearDataset(
        person=person,
        benunit=pd.DataFrame({"benunit_id": np.arange(1, n + 1)}),
        household=pd.DataFrame(
            {
                "household_id": np.arange(1, n + 1),
                "region": ["LONDON"] * n,
                "tenure_type": ["RENT_PRIVATELY"] * n,
                "council_tax": [1_500.0] * n,
                "rent": [12_000.0] * n,
                "household_weight": [1_000.0] * n,
            }
        ),
        fiscal_year=year,
        isa_income_contract=deepcopy(contract),
        savings_income_projection=rule,
    )


PEOPLE = [
    {
        "savings_interest_income": 2_000,
        "non_cash_isa_cash_interest": 100,
        "other_investment_income": 300,
        "individual_savings_account_interest_income": 500,
    },
    {
        "savings_interest_income": 40_000,
        "non_cash_isa_cash_interest": 0,
        "other_investment_income": 9_000,
        "individual_savings_account_interest_income": 1_200,
    },
]


@pytest.mark.parametrize("contract", [LEGACY, ADDITIVE], ids=["legacy", "additive"])
def test_projection_from_2023_24_reaches_the_obr_level_in_2025_26(contract):
    """Weighted savings income in 2025-26 over 2023-24 is the OBR's growth.

    Weights grow by population and each person's income by the per-person
    series, so the total grows by the OBR's aggregate up to the 4-decimal
    rounding of the stored series. Under the legacy contract the stored
    amount is gross of ISA interest, which is what grows.
    """
    projected = extend_single_year_dataset(
        dataset(2023, contract, PEOPLE), PARAMETERS, end_year=2027
    )
    obr = (1 + OBR_SAVINGS_INCOME_GROWTH[2024] / 100) * (
        1 + OBR_SAVINGS_INCOME_GROWTH[2025] / 100
    )

    def total(year, name):
        data = projected.datasets[year]
        weight = data.household.household_weight.values
        return float((data.person[name].values * weight).sum())

    for name in SAVINGS_INPUTS:
        assert total(2025, name) / total(2023, name) == pytest.approx(obr, rel=2e-4)
    if contract == ADDITIVE:
        isa = "individual_savings_account_interest_income"
        assert total(2025, isa) / total(2023, isa) == pytest.approx(obr, rel=2e-4)
    # After 2025-26 the projection follows GDP per head, as before.
    for year in (2026, 2027):
        for name in SAVINGS_INPUTS:
            before = projected.datasets[year - 1].person[name].values
            after = projected.datasets[year].person[name].values
            np.testing.assert_allclose(
                after, before * (1 + at(YOY.obr.per_capita.gdp, year)), rtol=1e-12
            )


@pytest.mark.parametrize("contract", [LEGACY, ADDITIVE], ids=["legacy", "additive"])
def test_projection_before_2022_23_follows_gdp_per_head(contract):
    """The series starts in 2022-23, so a 2020-21 dataset grows by GDP per
    head into 2021-22, not by a backdated 2022-23 rate, then by the series."""
    gdp_2021 = at(YOY.obr.per_capita.gdp, 2021)
    savings_2022 = at(YOY.obr.per_capita.savings_income, 2022)
    assert gdp_2021 != pytest.approx(savings_2022)
    projected = extend_single_year_dataset(
        dataset(2020, contract, PEOPLE), PARAMETERS, end_year=2022
    )
    for year, growth in ((2021, gdp_2021), (2022, savings_2022)):
        for name in SAVINGS_INPUTS:
            before = projected.datasets[year - 1].person[name].values
            after = projected.datasets[year].person[name].values
            np.testing.assert_allclose(after, before * (1 + growth), rtol=1e-12)


@pytest.mark.parametrize("contract", [LEGACY, ADDITIVE], ids=["legacy", "additive"])
def test_undeclared_data_grows_savings_income_by_gdp_per_head_every_year(contract):
    """Data built before the declaration existed projects as it did before
    the OBR series was added: by GDP per head in every year, 2023-24 to
    2025-26 included. Legacy ISA interest stays flat."""
    undeclared = dataset(2020, contract, PEOPLE, rule=None)
    assert undeclared.savings_income_projection == GDP_PER_HEAD
    projected = extend_single_year_dataset(undeclared, PARAMETERS, end_year=2027)
    assert projected.savings_income_projection == GDP_PER_HEAD
    names = list(SAVINGS_INPUTS)
    if contract == ADDITIVE:
        names.append("individual_savings_account_interest_income")
    for year in range(2021, 2028):
        growth = at(YOY.obr.per_capita.gdp, year)
        for name in names:
            before = projected.datasets[year - 1].person[name].values
            after = projected.datasets[year].person[name].values
            np.testing.assert_allclose(after, before * (1 + growth), rtol=1e-12)


@settings(max_examples=60, deadline=None)
@given(
    year=st.integers(min_value=2015, max_value=2031),
    rule=st.sampled_from([None, GDP_PER_HEAD, OBR_SAVINGS_INCOME_2022_2025]),
    additive=st.booleans(),
    amounts=st.lists(
        st.tuples(
            st.floats(min_value=0, max_value=5e6, allow_nan=False),
            st.floats(min_value=0, max_value=5e5, allow_nan=False),
            st.floats(min_value=0, max_value=5e6, allow_nan=False),
            st.floats(min_value=0, max_value=5e4, allow_nan=False),
        ),
        min_size=1,
        max_size=4,
    ),
)
def test_each_year_grows_every_savings_input_by_the_same_rate(
    year, rule, additive, amounts
):
    """One year of projection multiplies each savings input by 1 + growth.

    The rate is growth_rate's for the year projected into under the declared
    rule (GDP per head when none is declared), the same for the
    YAML-mapped inputs and the code paths for gross legacy interest and
    additive ISA interest (a differential check between them). Amounts stay
    non-negative. Legacy ISA interest stays flat, and the non-cash part of it
    grows no further than that total.
    """
    contract = ADDITIVE if additive else LEGACY
    people = [
        {
            "savings_interest_income": gross + isa if not additive else gross,
            "non_cash_isa_cash_interest": min(noncash, isa),
            "other_investment_income": other,
            "individual_savings_account_interest_income": isa,
        }
        for gross, isa, other, noncash in amounts
    ]
    previous = dataset(year, contract, people, rule=rule)
    current = previous.copy()
    current.time_period = str(year + 1)
    apply_single_year_uprating(current, previous, PARAMETERS)
    factor = 1 + growth_rate(
        PARAMETERS,
        SAVINGS_INCOME_GROWTH,
        str(year + 1),
        rule or DEFAULT_SAVINGS_INCOME_PROJECTION,
    )
    names = list(SAVINGS_INPUTS)
    if additive:
        names.append("individual_savings_account_interest_income")
    for name in names:
        before = previous.person[name].values
        after = current.person[name].values
        expected = before * factor
        if name == "non_cash_isa_cash_interest" and not additive:
            expected = np.minimum(
                expected,
                previous.person["individual_savings_account_interest_income"].values,
            )
        np.testing.assert_allclose(after, expected, rtol=1e-12, atol=1e-9)
        assert (after >= 0).all()
    if not additive:
        isa = "individual_savings_account_interest_income"
        np.testing.assert_array_equal(
            current.person[isa].values, previous.person[isa].values
        )


# The declaration travels with the data, and data that comes back from a file
# or a copy projects by it (assert_projects_by, below).


@pytest.mark.parametrize("rule", [GDP_PER_HEAD, OBR_SAVINGS_INCOME_2022_2025])
def test_a_single_year_file_keeps_its_rule(tmp_path, rule):
    path = tmp_path / "single.h5"
    dataset(2023, ADDITIVE, PEOPLE, rule=rule).save(str(path))
    with h5py.File(path, "r") as file:
        assert file.attrs[SAVINGS_INCOME_PROJECTION_KEY] == rule
    assert read_savings_income_projection(path) == rule
    assert_projects_by(UKSingleYearDataset(str(path)), rule)


def test_a_file_without_the_attribute_reads_as_gdp_per_head(tmp_path):
    path = tmp_path / "old.h5"
    dataset(2023, ADDITIVE, PEOPLE).save(str(path))
    with h5py.File(path, "a") as file:
        del file.attrs[SAVINGS_INCOME_PROJECTION_KEY]
    assert read_savings_income_projection(path) is None
    assert UKSingleYearDataset(str(path)).savings_income_projection == GDP_PER_HEAD
    write_savings_income_projection(path, OBR_SAVINGS_INCOME_2022_2025)
    assert read_savings_income_projection(path) == OBR_SAVINGS_INCOME_2022_2025


def test_a_declaration_that_contradicts_the_file_is_refused(tmp_path):
    path = tmp_path / "obr.h5"
    dataset(2023, ADDITIVE, PEOPLE).save(str(path))
    with pytest.raises(ValueError, match="disagree"):
        UKSingleYearDataset(str(path), savings_income_projection=GDP_PER_HEAD)
    # Repeating the file's own rule is not a contradiction.
    assert (
        UKSingleYearDataset(
            str(path), savings_income_projection=OBR_SAVINGS_INCOME_2022_2025
        ).savings_income_projection
        == OBR_SAVINGS_INCOME_2022_2025
    )


def test_an_unknown_rule_is_refused(tmp_path):
    for rule in ("cpi", "", False, 0):
        with pytest.raises(ValueError, match="unknown rule"):
            dataset(2023, ADDITIVE, PEOPLE, rule=rule)
    path = tmp_path / "bad.h5"
    dataset(2023, ADDITIVE, PEOPLE).save(str(path))
    with h5py.File(path, "a") as file:
        file.attrs[SAVINGS_INCOME_PROJECTION_KEY] = "cpi"
    with pytest.raises(ValueError, match="unknown rule"):
        UKSingleYearDataset(str(path))


@pytest.mark.parametrize("rule", [GDP_PER_HEAD, OBR_SAVINGS_INCOME_2022_2025])
def test_projection_copies_and_multi_year_files_keep_the_rule(tmp_path, rule):
    projected = extend_single_year_dataset(
        dataset(2023, ADDITIVE, PEOPLE, rule=rule), PARAMETERS, end_year=2026
    )
    assert {projected[year].savings_income_projection for year in projected.years} == {
        rule
    }
    assert projected.copy().savings_income_projection == rule
    assert_projects_by(projected.copy()[2023], rule)
    path = tmp_path / "multi.h5"
    projected.save(str(path))
    with h5py.File(path, "r") as file:
        assert file.attrs[SAVINGS_INCOME_PROJECTION_KEY] == rule
    reloaded = UKMultiYearDataset(str(path))
    assert {reloaded[year].savings_income_projection for year in reloaded.years} == {
        rule
    }
    assert_projects_by(reloaded[2023], rule)


def test_a_multi_year_dataset_refuses_mixed_rules():
    first = dataset(2023, ADDITIVE, PEOPLE, rule=GDP_PER_HEAD)
    second = dataset(2024, ADDITIVE, PEOPLE, rule=OBR_SAVINGS_INCOME_2022_2025)
    with pytest.raises(ValueError, match="different rules"):
        UKMultiYearDataset(datasets=[first, second])


def test_core_datasets_declare_through_an_attribute_or_their_file(tmp_path):
    assert (
        core_dataset_savings_income_projection(
            SimpleNamespace(savings_income_projection=OBR_SAVINGS_INCOME_2022_2025)
        )
        == OBR_SAVINGS_INCOME_2022_2025
    )
    assert core_dataset_savings_income_projection(SimpleNamespace()) == GDP_PER_HEAD
    path = tmp_path / "core.h5"
    dataset(2023, ADDITIVE, PEOPLE).save(str(path))
    assert (
        core_dataset_savings_income_projection(SimpleNamespace(file_path=str(path)))
        == OBR_SAVINGS_INCOME_2022_2025
    )


# Data that goes into a simulation and comes back out declares the rule it
# went in with, and projects by it.


def projected_factor(rule, start, end):
    """What projection multiplies each person's savings income by from
    ``start`` to ``end`` under ``rule``."""
    factor = 1.0
    for year in range(start + 1, end + 1):
        factor *= 1 + growth_rate(PARAMETERS, SAVINGS_INCOME_GROWTH, str(year), rule)
    return factor


def test_the_rules_project_2023_24_to_2025_26_differently():
    """So each round trip below tells a kept rule from a dropped one."""
    assert projected_factor(OBR_SAVINGS_INCOME_2022_2025, 2023, 2025) != pytest.approx(
        projected_factor(GDP_PER_HEAD, 2023, 2025), rel=0.01
    )


def assert_grows_by(projected, rule, start=2023, end=2025):
    # Data that has been through a simulation holds float32 amounts.
    for name in ("non_cash_isa_cash_interest", "other_investment_income"):
        np.testing.assert_allclose(
            projected[end].person[name].values,
            projected[start].person[name].values * projected_factor(rule, start, end),
            rtol=1e-6,
        )


def assert_projects_by(single_year, rule):
    """A single-year dataset declares ``rule`` and projects by it."""
    assert single_year.savings_income_projection == rule
    projected = extend_single_year_dataset(single_year, PARAMETERS, end_year=2025)
    assert projected.savings_income_projection == rule
    assert_grows_by(projected, rule, start=int(single_year.time_period))


@pytest.mark.parametrize("rule", [None, OBR_SAVINGS_INCOME_2022_2025])
def test_a_simulation_projects_by_and_exports_the_rule(rule):
    """A simulation built from the data projects by its rule. Its input
    frames declare the same rule, and datasets exported from it or from its
    clones declare it and project by it."""
    sim = Microsimulation(dataset=dataset(2023, ADDITIVE, PEOPLE, rule=rule))
    expected = rule or GDP_PER_HEAD
    assert sim._savings_income_projection == expected
    assert_grows_by(sim.dataset, expected)
    assert sim.to_input_dataframe().attrs[SAVINGS_INCOME_PROJECTION_KEY] == expected
    for source in (sim, sim.clone()):
        assert_projects_by(
            UKSingleYearDataset.from_simulation(source, fiscal_year=2023), expected
        )


@pytest.mark.parametrize("rule", ["", False, 0, "cpi"])
def test_an_invalid_rule_given_to_an_export_is_refused_not_ignored(rule):
    sim = Microsimulation(dataset=dataset(2023, ADDITIVE, PEOPLE))
    with pytest.raises(ValueError, match="unknown rule"):
        UKSingleYearDataset.from_simulation(
            sim, fiscal_year=2023, savings_income_projection=rule
        )


@pytest.mark.parametrize("rule", [None, OBR_SAVINGS_INCOME_2022_2025])
def test_an_input_frame_reloads_with_its_rule(rule):
    exported = Microsimulation(
        dataset=dataset(2023, ADDITIVE, PEOPLE, rule=rule)
    ).to_input_dataframe()
    reloaded = Microsimulation(dataset=exported)
    expected = rule or GDP_PER_HEAD
    assert reloaded._savings_income_projection == expected
    assert_projects_by(reloaded.dataset[2023], expected)


NEARLY_ALL_NON_CASH = {
    "savings_interest_income": 2_000,
    "non_cash_isa_cash_interest": 475,
    "other_investment_income": 300,
    "individual_savings_account_interest_income": 500,
}


@pytest.mark.parametrize("contract", [LEGACY, ADDITIVE], ids=["legacy", "additive"])
@pytest.mark.parametrize("years", [(2026,), (2025, 2026)], ids=["one", "several"])
def test_a_projected_isa_part_is_at_most_its_total(contract, years):
    """Legacy data hold the ISA total flat, so its non-cash part, £475 of
    £500 in 2026, stops at £500. Additive data grow both alike."""
    singles = [dataset(year, contract, [NEARLY_ALL_NON_CASH]) for year in years]
    source = singles[0] if len(years) == 1 else UKMultiYearDataset(datasets=singles)
    simulation = Microsimulation(dataset=source)
    for year in range(2026, 2036):
        part = float(simulation.calculate("non_cash_isa_cash_interest", year).iloc[0])
        total = float(
            simulation.calculate(
                "individual_savings_account_interest_income", year
            ).iloc[0]
        )
        assert part <= total, year
        if contract == ADDITIVE:
            assert part == pytest.approx(0.95 * total, rel=1e-5), year
        elif year > 2027:
            assert (part, total) == (500, 500), year
    assert simulation.calculate("non_cash_isa_cash_interest", 2026).iloc[0] == 475


def test_a_missing_year_between_two_grows_from_the_earlier_one():
    """A year a dataset leaves out grows from the year before it, not towards
    the one after: 1.3366 into 2024-25."""
    simulation = Microsimulation(
        dataset=UKMultiYearDataset(
            datasets=[dataset(year, ADDITIVE, PEOPLE[:1]) for year in (2023, 2025)]
        )
    )
    for name, amount in PEOPLE[0].items():
        assert simulation.calculate(name, 2024).iloc[0] == pytest.approx(
            amount * 1.3366, abs=0.03
        ), name
        assert simulation.calculate(name, 2025).iloc[0] == amount, name


@pytest.mark.parametrize("rule", [None, OBR_SAVINGS_INCOME_2022_2025])
def test_a_filtered_household_keeps_its_rule(rule):
    sim = Microsimulation(dataset=dataset(2023, ADDITIVE, PEOPLE, rule=rule))
    extract = filter_dataset(sim, household_id=1, year=2023)
    expected = rule or GDP_PER_HEAD
    assert_projects_by(extract, expected)
    assert Microsimulation(dataset=extract)._savings_income_projection == expected


def core_arrays(source):
    """A dataset's arrays as a policyengine-core Dataset holds them."""
    arrays = {}
    for table in source.tables:
        for name in table.columns:
            values = table[name].to_numpy()
            possible_values = getattr(system.variables[name], "possible_values", None)
            if possible_values is not None:
                values = np.asarray(possible_values.encode(values))
            arrays[name] = {source.time_period: values}
    return arrays


class InMemoryCore(Dataset):
    """A fixture-scale policyengine-core Dataset."""

    def __init__(self, arrays):
        self.arrays = arrays

    def load_dataset(self):
        return self.arrays


@pytest.mark.parametrize("rule", [None, OBR_SAVINGS_INCOME_2022_2025])
@pytest.mark.parametrize("source_kind", ["core-h5", "core"])
def test_a_core_dataset_projects_by_its_rule(source_kind, rule, tmp_path):
    """A Core-format file declares the rule in the same H5 root attribute,
    and a Core Dataset object through a savings_income_projection
    attribute."""
    arrays = core_arrays(dataset(2023, LEGACY, PEOPLE, rule=None))
    if source_kind == "core-h5":
        source = tmp_path / "core.h5"
        with h5py.File(source, "w") as file:
            for name, periods in arrays.items():
                for period, values in periods.items():
                    file.create_dataset(f"{name}/{period}", data=values)
        if rule is not None:
            write_savings_income_projection(source, rule)
        source = str(source)
    else:
        source = InMemoryCore(arrays)
        if rule is not None:
            source.savings_income_projection = rule
    sim = Microsimulation(dataset=source)
    expected = rule or GDP_PER_HEAD
    assert sim._savings_income_projection == expected
    assert sim.dataset.savings_income_projection == expected
    assert_grows_by(sim.dataset, expected)
