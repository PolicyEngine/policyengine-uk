"""gov.contrib.policyengine.disable_simulated_benefits sets benefits to the
amounts the survey reports.

The reform could not run: policyengine_uk's Simulation never set
tax_benefit_system.simulation, through which a structural reform reaches the
simulation, and the benefit list named five <benefit>_reported variables
that no longer exist. These tests build small datasets and turn the reform on
before the data load. A reform= dict, applied after the load, turns it on as
well: parameter changes come before the structural reforms are created on
both routes.

The survey reports one winter heating payment (FRS benefit code 62, in
winter_fuel_allowance_reported) for every respondent, Scotland included.
Invariants, for every household and each of the reform's years:

1. Conservation: winter_fuel_allowance + pawhp equals the household's
   reported winter heating payment, so the report is counted once in
   household income (both variables are in household_benefits once).
2. Placement: the report is pawhp for a household living in Scotland that
   year, in the years PAWHP is paid (from the 2024 qualifying week), and
   winter_fuel_allowance otherwise. Where the household lives is read in
   each year, so a household that moves into or out of Scotland changes
   scheme with the move.
3. Differential: household_benefits exceeds that of the same dataset with no
   reported winter heating payment by the report, plus the pensioner
   Cost-of-Living Payment it brings in 2022-23 and 2023-24.
"""

import numpy as np
import pandas as pd
import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from policyengine_uk import CountryTaxBenefitSystem, Microsimulation, Simulation
from policyengine_uk.data import UKMultiYearDataset
from policyengine_uk.data.dataset_schema import UKSingleYearDataset
from policyengine_uk.reforms.policyengine.disable_simulated_benefits import (
    BENEFITS,
    YEARS_IN_FUTURE,
)
from policyengine_uk.utils.scenario import Scenario

SYSTEM = CountryTaxBenefitSystem()
REFORM_ON = Scenario(
    applied_before_data_load=True,
    parameter_changes={"gov.contrib.policyengine.disable_simulated_benefits": True},
)
REGIONS = [
    "NORTH_EAST",
    "NORTH_WEST",
    "YORKSHIRE",
    "EAST_MIDLANDS",
    "WEST_MIDLANDS",
    "EAST_OF_ENGLAND",
    "LONDON",
    "SOUTH_EAST",
    "SOUTH_WEST",
    "WALES",
    "SCOTLAND",
    "NORTHERN_IRELAND",
]
FIRST_PAWHP_YEAR = 2024
# Simulated benefits with a reported counterpart that the reform does not
# set from BENEFITS, and why.
NOT_IN_BENEFITS = {
    "winter_fuel_allowance": "set with pawhp from the one reported winter heating payment",
    "carers_allowance": "set with carer_support_payment from the one reported Carer's Allowance",
    "maternity_allowance": "already the reported amount, with the switch to an assessed award held off",
    "employee_pension_contributions": "not a benefit",
    "tax": "not a benefit",
    "bus_fare_spending": "not a benefit (household bus and coach spending)",
}
PROPERTY_SETTINGS = settings(
    max_examples=4,
    deadline=None,
    derandomize=True,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.data_too_large],
)


def dataset(year, regions, winter_heating, pension_credit=None):
    """One pensioner per household, with a reported State Pension, winter
    heating payment and (optionally) Pension Credit."""
    n = len(regions)
    ids = np.arange(1, n + 1)
    person = pd.DataFrame(
        {
            "person_id": ids,
            "person_benunit_id": ids,
            "person_household_id": ids,
            "age": [72] * n,
            "state_pension_reported": [10_000.0] * n,
            "winter_fuel_allowance_reported": [float(x) for x in winter_heating],
            "pension_credit_reported": [float(x) for x in (pension_credit or [0] * n)],
        }
    )
    household = pd.DataFrame(
        {
            "household_id": ids,
            "region": regions,
            "household_weight": [1.0] * n,
            "tenure_type": ["OWNED_OUTRIGHT"] * n,
            "council_tax": [0.0] * n,
            "rent": [0.0] * n,
        }
    )
    return UKSingleYearDataset(
        person=person,
        benunit=pd.DataFrame({"benunit_id": ids}),
        household=household,
        fiscal_year=year,
    )


def values(simulation, variable, year):
    return np.asarray(simulation.calculate(variable, year), dtype=float)


def check_winter_heating(simulation, regions, winter_heating, first_year):
    """regions: each household's region, the same in every year, or a dict of
    them by year."""
    reported = np.asarray(winter_heating, dtype=float)
    for year in range(first_year, first_year + YEARS_IN_FUTURE):
        regions_in_year = regions[year] if isinstance(regions, dict) else regions
        in_scotland = np.asarray(regions_in_year) == "SCOTLAND"
        wfa = values(simulation, "winter_fuel_allowance", year)
        pawhp = values(simulation, "pawhp", year)
        np.testing.assert_allclose(wfa + pawhp, reported, err_msg=str(year))
        paid_as_pawhp = in_scotland & (year >= FIRST_PAWHP_YEAR)
        np.testing.assert_allclose(
            pawhp, np.where(paid_as_pawhp, reported, 0), err_msg=str(year)
        )
        np.testing.assert_allclose(
            wfa, np.where(paid_as_pawhp, 0, reported), err_msg=str(year)
        )


def test_every_listed_benefit_has_a_reported_amount():
    missing = [name for name in BENEFITS if f"{name}_reported" not in SYSTEM.variables]
    assert not missing, missing


def test_every_simulated_benefit_with_a_reported_amount_is_set():
    reported = {
        name[: -len("_reported")]
        for name in SYSTEM.variables
        if name.endswith("_reported") and name[: -len("_reported")] in SYSTEM.variables
    }
    unlisted = reported - set(BENEFITS) - set(NOT_IN_BENEFITS)
    assert not unlisted, unlisted


def test_no_benefit_is_both_listed_and_excluded():
    """winter_fuel_allowance in particular stays out of BENEFITS. The winter
    heating split sets it from the report; a generic entry as well would be
    harmless only while the split runs after the generic loop."""
    both = set(BENEFITS) & set(NOT_IN_BENEFITS)
    assert not both, both


@pytest.mark.parametrize("simulation_class", [Simulation, Microsimulation])
def test_reform_sets_reported_benefits(simulation_class):
    """The reform runs, and a listed benefit takes its reported amount."""
    simulation = simulation_class(
        dataset=dataset(2023, ["SCOTLAND", "LONDON"], [250, 300], [1_500, 0]),
        scenario=REFORM_ON,
    )
    for year in [2023, 2026, 2032]:
        np.testing.assert_allclose(
            values(simulation, "pension_credit", year), [1_500, 0]
        )
        np.testing.assert_allclose(
            values(simulation, "state_pension", year), [10_000, 10_000]
        )


def test_reform_pays_reported_maternity_allowance_over_an_assessed_award():
    """Both people report £1,000 of Maternity Allowance. The first also has an
    assessed award: £172.48 x 10 = £1,724.80 in 2023-24."""
    source = dataset(2023, ["LONDON", "LONDON"], [0, 0])
    source.person["age"] = [30, 30]
    source.person["state_pension_reported"] = [0.0, 0.0]
    source.person["maternity_allowance_reported"] = [1_000.0, 1_000.0]
    source.person["maternity_allowance_use_assessed_award"] = [True, False]
    source.person["maternity_allowance_assessed_basis"] = ["SELF_EMPLOYED_CLASS_2"] * 2
    source.person["maternity_allowance_assessed_weeks_in_work"] = [40, 40]
    source.person["maternity_allowance_assessed_payable_weeks"] = [10, 10]

    without_reform = Simulation(dataset=source.copy())
    np.testing.assert_allclose(
        values(without_reform, "maternity_allowance", 2023),
        [1_724.80, 1_000],
        rtol=1e-6,
    )
    simulation = Simulation(dataset=source, scenario=REFORM_ON)
    np.testing.assert_allclose(
        values(simulation, "maternity_allowance", 2023), [1_000, 1_000]
    )
    for year in [2026, 2032]:
        reported = values(simulation, "maternity_allowance_reported", year)
        assert (reported >= 1_000).all()
        np.testing.assert_allclose(
            values(simulation, "maternity_allowance", year), reported
        )


@pytest.mark.parametrize("simulation_class", [Simulation, Microsimulation])
@pytest.mark.parametrize("first_year", [2023, 2025])
def test_reported_winter_heating_is_counted_once(simulation_class, first_year):
    regions = ["SCOTLAND", "LONDON", "WALES", "NORTHERN_IRELAND", "SCOTLAND"]
    winter_heating = [250, 300, 200, 100, 0]
    simulation = simulation_class(
        dataset=dataset(first_year, regions, winter_heating), scenario=REFORM_ON
    )
    check_winter_heating(simulation, regions, winter_heating, first_year)


@pytest.mark.parametrize("simulation_class", [Simulation, Microsimulation])
def test_reform_set_after_the_data_load_counts_the_report_once(simulation_class):
    regions = ["SCOTLAND", "LONDON", "WALES", "NORTHERN_IRELAND", "SCOTLAND"]
    winter_heating = [250, 300, 200, 100, 0]
    simulation = simulation_class(
        dataset=dataset(2023, regions, winter_heating),
        reform={"gov.contrib.policyengine.disable_simulated_benefits": True},
    )
    check_winter_heating(simulation, regions, winter_heating, 2023)


def test_household_benefits_include_the_report_once():
    regions = ["SCOTLAND", "LONDON", "WALES", "NORTHERN_IRELAND"]
    winter_heating = [250, 300, 200, 100]
    with_report = Simulation(
        dataset=dataset(2023, regions, winter_heating), scenario=REFORM_ON
    )
    without_report = Simulation(
        dataset=dataset(2023, regions, [0] * len(regions)), scenario=REFORM_ON
    )
    for year in range(2023, 2023 + YEARS_IN_FUTURE):
        change = {
            name: values(with_report, name, year) - values(without_report, name, year)
            for name in [
                "household_benefits",
                "hbai_household_net_income",
                "cost_of_living_support_payment",
            ]
        }
        # The pensioner Cost-of-Living Payment is £300 in 2023-24 and keyed
        # on the Winter Fuel Payment, which covered Scotland that winter.
        expected_col = 300 if year == 2023 else 0
        np.testing.assert_allclose(
            change["cost_of_living_support_payment"], expected_col
        )
        for name in ["household_benefits", "hbai_household_net_income"]:
            np.testing.assert_allclose(
                change[name], np.asarray(winter_heating) + expected_col, err_msg=name
            )


@PROPERTY_SETTINGS
@given(
    first_year=st.sampled_from([2022, 2023, 2024, 2025]),
    households=st.lists(
        st.tuples(
            st.sampled_from(REGIONS),
            st.sampled_from([0, 100, 150.5, 200, 250, 300, 600]),
        ),
        min_size=1,
        max_size=6,
    ),
)
def test_reported_winter_heating_is_conserved(first_year, households):
    regions = [region for region, _ in households]
    winter_heating = [amount for _, amount in households]
    simulation = Simulation(
        dataset=dataset(first_year, regions, winter_heating), scenario=REFORM_ON
    )
    check_winter_heating(simulation, regions, winter_heating, first_year)


def pensioner_situation(regions_by_year):
    """One pensioner of 72 who reports a £300 winter heating payment in the
    first year and lives in each year where regions_by_year says."""
    years = list(regions_by_year)
    return {
        "people": {
            "pensioner": {
                "age": {year: 72 + year - years[0] for year in years},
                "winter_fuel_allowance_reported": {years[0]: 300},
            }
        },
        "benunits": {"family": {"members": ["pensioner"]}},
        "households": {"home": {"members": ["pensioner"], "region": regions_by_year}},
    }


@pytest.mark.parametrize(
    "before, after", [("LONDON", "SCOTLAND"), ("SCOTLAND", "LONDON")]
)
def test_a_household_that_moves_is_paid_under_each_years_scheme(before, after):
    """The split reads the country in each year: a household's outputs in a
    year equal those of a household that has lived in that year's country
    throughout."""
    first = 2025
    years = range(first, first + YEARS_IN_FUTURE)
    moved = {year: before if year == first else after for year in years}
    stayed = {year: after for year in years}
    simulation = Simulation(situation=pensioner_situation(moved), scenario=REFORM_ON)
    control = Simulation(situation=pensioner_situation(stayed), scenario=REFORM_ON)
    check_winter_heating(
        simulation, {year: [moved[year]] for year in years}, [300], first
    )
    for year in years[1:]:
        for name in [
            "winter_fuel_allowance",
            "pawhp",
            "household_benefits",
            "hbai_household_net_income",
        ]:
            np.testing.assert_allclose(
                values(simulation, name, year),
                values(control, name, year),
                err_msg=f"{name} {year}",
            )


@PROPERTY_SETTINGS
@given(
    first_year=st.sampled_from([2022, 2023, 2024, 2025]),
    households=st.lists(
        st.tuples(
            st.lists(
                st.sampled_from(["SCOTLAND", "LONDON", "NORTHERN_IRELAND"]),
                min_size=YEARS_IN_FUTURE,
                max_size=YEARS_IN_FUTURE,
            ),
            st.sampled_from([0, 150.5, 300]),
        ),
        min_size=1,
        max_size=4,
    ),
)
def test_reported_winter_heating_follows_each_years_country(first_year, households):
    """Conservation and placement in every year, with each household's region
    drawn afresh for each year (a multi-year dataset)."""
    years = range(first_year, first_year + YEARS_IN_FUTURE)
    regions_by_year = {
        year: [path[i] for path, _ in households] for i, year in enumerate(years)
    }
    winter_heating = [amount for _, amount in households]
    simulation = Simulation(
        dataset=UKMultiYearDataset(
            datasets=[
                dataset(year, regions_by_year[year], winter_heating) for year in years
            ]
        ),
        scenario=REFORM_ON,
    )
    check_winter_heating(simulation, regions_by_year, winter_heating, first_year)
