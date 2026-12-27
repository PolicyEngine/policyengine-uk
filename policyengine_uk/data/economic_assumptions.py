from policyengine_uk.data import UKMultiYearDataset, UKSingleYearDataset
from policyengine_uk.data.capital_gains_projection import (
    CGT_DATASET_INPUTS,
    CGT_INDEX_PATH,
)
from policyengine_uk.data.savings_income_projection import (
    DEFAULT_SAVINGS_INCOME_PROJECTION,
    OBR_SAVINGS_INCOME_2022_2025,
    SAVINGS_INCOME_SERIES_YEARS,
    uniform_savings_income_projection,
    validate_savings_income_projection,
)
from policyengine_uk.data.isa_income import (
    ISA_INTEREST,
    SAVINGS_INTEREST,
    effective_tax_free,
    gross_interest,
    legacy_projection_source,
    ordinary_interest,
)
from policyengine_uk.data.entity_contract import align_years
from policyengine_uk.parameters.gov.economic_assumptions.create_uk_total_growth import (
    UK_TOTAL_GROWTH,
)

import copy
import hashlib
from types import MappingProxyType

import yaml
from policyengine_core.parameters import ParameterNode
from policyengine_core.simulations.simulation import _uprating_index_value
from pathlib import Path
import numpy as np
import pandas as pd
import logging

from policyengine_uk.utils.state_pension import SPLIT_INPUTS
from policyengine_uk.utils.stochastic import splitmix64_uniform
from policyengine_uk.utils.stored_draws import (
    STUDENT_LOAN_TAKE_UP,
    check_boolean_input,
)

# Approximate take-up rate for assigning loans to tertiary-educated NONE people.
# This represents P(has loan AND earning above threshold | tertiary educated).
# Derived from SLC forecasts (~4M Plan 2 above threshold) vs UK graduate
# population (~8-10M in relevant age bands), giving roughly 40-50%.
# We use a conservative 0.4 as many graduates have paid off loans or earn
# below threshold.
_GRADUATE_LOAN_TAKE_UP = 0.4

_ENGLAND_REGIONS = {
    "NORTH_EAST",
    "NORTH_WEST",
    "YORKSHIRE",
    "EAST_MIDLANDS",
    "WEST_MIDLANDS",
    "EAST_OF_ENGLAND",
    "LONDON",
    "SOUTH_EAST",
    "SOUTH_WEST",
}

_PLAN1_WRITEOFF_YEARS = 29
# Plan 1 loans first paid before 1 September 2006 (the 2005 and earlier
# intakes) are written off at 65 instead (GOV.UK, "When your student loan
# gets written off or cancelled").
_PLAN1_LAST_AGE_65_WRITEOFF_UNI_START = 2005
_PLAN1_WRITEOFF_AGE = 65

# The first university intakes of income-contingent (Plan 1), Plan 2 and
# Plan 5 loans. The oldest holder of a plan in the year the data describe
# started university in its first intake, at 18.
_PLAN1_FIRST_UNI_START = 1998
_PLAN2_FIRST_UNI_START = 2012
_PLAN5_FIRST_UNI_START = 2023

# Salt for the student loan take-up draws, keyed on person_id. Other salts of
# splitmix64_uniform are used by variable formulas.
_STUDENT_LOAN_DRAW_SALT = 3

# The council tax growth series (a child of
# gov.economic_assumptions.yoy_growth.obr.council_tax) for each Region label.
# Northern Ireland has no council tax (the Local Government Finance Act 1992
# does not extend there; it levies domestic rates, carried in domestic_rates),
# OBR forecasts council tax for England, Scotland and Wales only, and the FRS
# gives Northern Ireland households none. So it has no series, and any council
# tax a dataset does give them is held flat. An unknown region takes England's
# series, the nearest to a Great Britain one: England raises 89% of the council
# tax OBR forecasts for 2025-26.
_COUNCIL_TAX_GROWTH_SERIES = {
    **dict.fromkeys(_ENGLAND_REGIONS, "england"),
    "WALES": "wales",
    "SCOTLAND": "scotland",
    "NORTHERN_IRELAND": None,
    "UNKNOWN": "england",
}

# The growth series (under gov.economic_assumptions.yoy_growth) of each Region
# label's water and sewerage charges (#2501). Ofwat's series is the average
# household bill in England and Wales. Scottish Water's charges follow limits
# set by the Water Industry Commission for Scotland. Northern Ireland has no
# domestic water charges, so any a dataset gives its households are held flat.
# Past PROJECTION_END_YEAR, policyengine-core grows the column by the index
# its variable declares (Ofwat's) in every country.
# An unknown region takes the England and Wales series, which covers most
# households in Great Britain.
WATER_BILLS_GROWTH = "gov.economic_assumptions.yoy_growth"
_WATER_GROWTH_SERIES = {
    **dict.fromkeys(_ENGLAND_REGIONS, "ofwat.water_bills"),
    "WALES": "ofwat.water_bills",
    "SCOTLAND": "scottish_water.water_bills",
    "NORTHERN_IRELAND": None,
    "UNKNOWN": "ofwat.water_bills",
}
# Inputs uprated by country in this module rather than through
# uprating_indices.yaml, so the index their variable declares must not grow
# them a second time after LEGACY_PROJECTION_END_YEAR.
COUNTRY_UPRATED_INPUTS = frozenset({"water_and_sewerage_charges"})

# Savings income (savings interest, ISA interest and other investment income)
# grows in dataset projection by the path the dataset declares it was
# calibrated to (savings_income_projection.py). Under the
# obr_savings_income_2022_2025 rule that is the OBR's savings income forecast
# per person from 2022-23 to 2025-26, and GDP per head in other years, like
# dividends and the other capital incomes. The OBR's series rises 35.0% in
# 2024-25 and 0.6% in 2025-26, where GDP per head rises 4.0% and 4.6%. It
# starts in 2022-23, so earlier years keep GDP per head rather than the
# parameter's backdated first value. A dataset that declares no rule grows
# savings income by GDP per head in every year, as before.
SAVINGS_INCOME_GROWTH = (
    "gov.economic_assumptions.yoy_growth.obr.per_capita.savings_income"
)
GDP_PER_HEAD_GROWTH = "gov.economic_assumptions.yoy_growth.obr.per_capita.gdp"
SAVINGS_INCOME_GROWTH_FIRST_YEAR, SAVINGS_INCOME_GROWTH_LAST_YEAR = (
    SAVINGS_INCOME_SERIES_YEARS[OBR_SAVINGS_INCOME_2022_2025]
)

# A UK total sums a column at the household weights, so it grows with both. Its
# own series, uk_totals, has no growth before the indices of the two start. The
# projection grows them in those years too, so it reads their series. In a
# dataset without weights each household counts as one in every year, so its
# totals grow with the column alone.
POPULATION_GROWTH = "gov.economic_assumptions.yoy_growth.ons.population"
UK_TOTAL_COLUMN_GROWTH = {
    f"gov.economic_assumptions.yoy_growth.uk_totals.{name}": (
        f"gov.economic_assumptions.yoy_growth.{path}"
    )
    for name, (path, _) in UK_TOTAL_GROWTH.items()
}


def growth_rate(
    parameters: ParameterNode,
    index_name: str,
    year,
    savings_income_projection: str = DEFAULT_SAVINGS_INCOME_PROJECTION,
) -> float:
    """Growth into ``year`` by the uprating_indices.yaml series ``index_name``.

    The savings income series applies only in the years the dataset's
    ``savings_income_projection`` rule gives it; GDP per head serves the
    other years, and every year under the default rule.
    """
    if index_name == SAVINGS_INCOME_GROWTH:
        years = SAVINGS_INCOME_SERIES_YEARS[
            validate_savings_income_projection(savings_income_projection)
        ]
        if years is None or not years[0] <= int(str(year)[:4]) <= years[1]:
            index_name = GDP_PER_HEAD_GROWTH
    return parameters.get_child(index_name)(year)


def uk_total_growth_rate(
    parameters: ParameterNode, index_name: str, year, weights_grow: bool
) -> float:
    """Growth into ``year`` of the UK totals listed under ``index_name``: the
    growth of the column they sum, combined with that of the household weights
    where ``weights_grow``."""
    column = parameters.get_child(UK_TOTAL_COLUMN_GROWTH[index_name])(year)
    if not weights_grow:
        return column
    weights = parameters.get_child(POPULATION_GROWTH)(year)
    return (1 + column) * (1 + weights) - 1


# The last year a single-year dataset is projected to: 2032, fiscal year
# 2032-33. An OBR forecast runs five years past the fiscal year it is made in,
# so one made in 2026-27 ends in 2031-32 (year 2031). yoy_growth.yaml holds the
# October 2026 forecast, which ends in 2031-32. Move this on as forecasts move.
#
# Every year up to here is a dataset year, grown from the year before by
# apply_single_year_uprating. A growth series with no value for a year grows
# at its latest rate, so a series that the October 2026 forecast ends in 2031
# holds its 2031-32 rate in 2032-33, and one that ends in 2030 (mortgage
# interest) holds its 2030-31 rate in 2031-32 and 2032-33.
#
# Past this year policyengine-core serves each stored input from the last
# projected year. An input whose variable has a formula is calculated by it
# instead (the complete pension_credit_reported_capital override defaults
# to -1, while financial observations are assessed separately); one whose
# variable has an `uprating` attribute is scaled by that index; any other,
# rent and council tax among them, is held at its last projected value.
# Simulation grows the household totals in STORED_HOUSEHOLD_TOTALS itself.
# A finite CGT scenario can shorten the whole dataset horizon; it never
# extends beyond the evidence declared by that scenario.
PROJECTION_END_YEAR = 2032

# Household totals that sum person inputs (`adds`) but that a dataset can
# store itself (#2740), each with the parts it stands for. For a year with no
# stored total, Core runs the sum, which falls to zero in data that store
# only the total, and Core does not let a variable declare both `adds` and
# `uprating`. So in a simulation built from data, Simulation grows the latest
# earlier stored total by the index its parts declare, as Core grows the
# parts, while the total still means what the data stored: a sum of exactly
# these parts, each a plain input. Core sums the parts where a reform changes
# that sum or a part, where the data hold no total for that year or an
# earlier one, or where they hold the parts for a later year than the total.
STORED_HOUSEHOLD_TOTALS = MappingProxyType(
    {
        "cash_isa": frozenset({"cash_isa_balance"}),
        "stocks_and_shares_isa": frozenset({"stocks_and_shares_isa_balance"}),
        "household_lifetime_isa_balance": frozenset({"lifetime_isa_balance"}),
    }
)

# Before this horizon was extended, Core uprated unmapped inputs from 2030.
# Preserve that behavior in the newly materialized years without changing
# projections for earlier years. Correcting historical mapping omissions is
# a separate change. Energy has its own declaration-aware projection below,
# so it must not also grow through the generic variable-index fallback.
LEGACY_PROJECTION_END_YEAR = 2030
DECLARED_ENERGY_INPUTS = frozenset(
    {
        "domestic_energy_consumption",
        "electricity_consumption",
        "gas_consumption",
    }
)
DATASET_UPRATING_EXCLUSIONS = DECLARED_ENERGY_INPUTS
# Both separated benefits must be explicit before BSP can be held nominally flat.
BEREAVEMENT_SPLIT_INPUTS = frozenset(
    {"war_widows_pension_reported", "widowed_parents_allowance_reported"}
)
# Keep each year's own observations unchanged. Uprating never grows these
# inputs from the previous year: a year keeps the value it stores, and a year
# without one uses the variable's estimate. extend_single_year_dataset deletes
# them from the later copies it makes. A caller that copies and relabels a year
# itself must delete them too, or use extend_single_year_dataset; otherwise the
# copy keeps the earlier year's value. Unused annual allowance comes from a
# moving window of three prior tax years (Finance Act 2004 s. 228A) (#2523).
# Housing Benefit protects a former rent for 12 months at most (#3654).
# A Childcare Grant assessment applies to one academic year. Without a
# fresh assessment the grant uses the household income proxy (#2604). A
# payroll tax report is the tax on that year's wages, so a projected year, with
# its own wages, uses the estimate too (#2108). A UC migration assessment
# belongs to the year its first assessment period starts (#1912).
# The Child Maintenance Service assesses the facts behind a maintenance rate for
# one year, so a later year needs all of its own (#669). The weeks of Northern
# Ireland's PIP supplementary payment belong to the tax year they are entered for;
# one award can span two (#3378). A pregnancy and a Lifetime ISA withdrawal happen
# once. A mortgage interest claim serves its waiting period once, insurance pays for
# a spell, and ESA's assessment phase normally lasts 13 weeks (#436). A Young Carer
# Grant application has its own 13 weeks before it (#3442).
# A Plan 2 borrower's course period ends, so each tax year needs its own answer
# (#3697). A tax return and the student loan deductions on a P60 are for one tax
# year (#3696). Projection drops these inputs. Simulation._is_one_year_input keeps the
# earlier UC pregnancy behaviour for 2020-21 and 2021-22.
ONE_YEAR_FACTS = frozenset(
    {
        "best_start_expected_babies",
        "best_start_foods_pregnancy_paid_weeks",
        "best_start_pregnancy_weeks",
        "housing_benefit_protected_social_rent",
        "lifetime_isa_withdrawals",
        "lifetime_isa_withdrawals_towards_first_home",
        "smi_esa_assessment_phase",
        "support_for_mortgage_interest_insurance_payments",
        "support_for_mortgage_interest_months_on_benefit",
        "uc_is_in_pregnancy_or_post_confinement_period",
        "young_carer_grant_carer_benefit_bar",
    }
)
YEAR_SPECIFIC_INPUTS = ONE_YEAR_FACTS | frozenset(
    {
        "child_maintenance_service_assessed_gross_weekly_income",
        "child_maintenance_service_assessed_route",
        "child_maintenance_service_basic_rate_assessment_confirmed",
        "child_maintenance_service_qualifying_children",
        "child_maintenance_service_relevant_other_children",
        "child_maintenance_service_shared_care_nights",
        "childcare_grant_assessed_dependants_income",
        "employment_income_tax_paid",
