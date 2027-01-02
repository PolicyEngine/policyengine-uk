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
from policyengine_uk.parameters.gov.economic_assumptions.create_economic_assumption_indices import (
    growth_horizon,
)
from policyengine_uk.parameters.gov.economic_assumptions.create_uk_total_growth import (
    UK_TOTAL_GROWTH,
)

import copy
import hashlib
from types import MappingProxyType

import yaml
from policyengine_core.parameters import Parameter, ParameterNode
from policyengine_core.parameters.operations.uprate_parameters import (
    uprate_parameter_from_base,
)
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
POPULATION_INDEX = "gov.economic_assumptions.indices.ons.population"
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
    parameters: ParameterNode,
    index_name: str,
    year,
    weights_grow: bool,
    *,
    weight_stored: bool = True,
) -> float:
    """Combine column growth with the growth of stored or carried weights."""
    column = parameters.get_child(UK_TOTAL_COLUMN_GROWTH[index_name])(year)
    if not weights_grow:
        return column
    if not weight_stored:
        # Core carries the weight by January index levels. Their ratio can
        # differ from the raw rate before the index starts or after a reform.
        index = parameters.get_child(POPULATION_INDEX)
        previous = _uprating_index_value(index, f"{int(year) - 1}-01-01")
        current = _uprating_index_value(index, f"{year}-01-01")
        if previous in (None, 0) or current is None:
            return column
        return (1 + column) * (current / previous) - 1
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
# Tax credits compare one year's income with the previous year's, so a later year
# needs its own (#3464).
# A Childcare Grant assessment applies to one academic year. Without a
# fresh assessment the grant uses the household income proxy (#2604). A
# payroll tax report is the tax on that year's wages, so a projected year, with
# its own wages, uses the estimate too (#2108). A UC migration assessment
# belongs to the year its first assessment period starts (#1912). The weeks of
# a contributory ESA award are paid once, in the year they are entered for, and
# the weekly pension that reduces it is the pension of that year (#3566).
# The part of a year that a benefit cap grace period covers is that year's
# (#1818). Earned income in the assessment periods before a request for a
# two-year-old's place belongs to that request (#3561).
# The Child Maintenance Service assesses the facts behind a maintenance rate for
# one year, so a later year needs all of its own (#669). The weeks of Northern
# Ireland's PIP supplementary payment belong to the tax year they are entered for;
# one award can span two (#3378). A pregnancy and a Lifetime ISA withdrawal happen
# once. A mortgage interest claim serves its waiting period once, insurance pays for
# a spell, and ESA's assessment phase normally lasts 13 weeks (#436). A Young Carer
# Grant application has its own 13 weeks before it (#3442).
# A Plan 2 borrower's course period ends, so each tax year needs its own answer
# (#3697). A tax return and the student loan deductions on a P60 are for one tax
# year (#3696). An award in the month to 25 February 2023 is a fact about the
# 2023-24 Cost of Living Payment, so an entry for another year says nothing about it
# (#3746). A start-up period, an adopter's first year and leave from work end within
# a year or so (#3286). Projection drops these inputs. Simulation._is_one_year_input
# still carries a UC pregnancy or start-up period into 2020-21 and 2021-22.
# The PIP descriptors and activity points carry forward by their own rule
# (utils/pip.py), which reads what was entered for each year and would take a
# copy in a later year for a new assessment (#1069). So a descriptor itself is
# held for its own year only, and the points and the award go on from it.
# Lease terms and rent values apply only in the year of grant (#2332).
ONE_YEAR_FACTS = frozenset(
    {
        "attendance_allowance_weeks",
        "best_start_expected_babies",
        "best_start_foods_pregnancy_paid_weeks",
        "best_start_pregnancy_weeks",
        "carer_support_payment_weeks",
        "confirmed_off_grid_heating_bills",
        "intermediate_hospitality_spending",
        "qualifying_admissions_spending",
        "qualifying_hospitality_spending",
        "reduced_hospitality_spending",
        "coronavirus_critical_worker_extra_income",
        "esa_contrib_assessed_assessment_phase_weeks",
        "esa_contrib_assessed_support_group_weeks",
        "esa_contrib_assessed_weekly_pension",
        "esa_contrib_assessed_work_related_group_weeks",
        "hospital_linked_stays_exceed_52_weeks",
        "has_other_uc_shared_rate_exemption",
        "housing_benefit_protected_social_rent",
        "is_before_child_benefit_terminal_date",
        "is_in_child_benefit_extension_period",
        "jsa_contrib_assessed_payable_weeks",
        "lifetime_isa_withdrawals",
        "lifetime_isa_withdrawals_towards_first_home",
        "new_non_residential_lease_rent_net_present_value_already_charged",
        "new_non_residential_lease_rent_net_present_value_reported",
        "new_non_residential_lease_term",
        "new_residential_lease_rent_net_present_value_already_charged",
        "new_residential_lease_rent_net_present_value_reported",
        "new_residential_lease_term",
        "sdlt_lease_grant_date",
        "pip_dl_communicating_verbally",
        "pip_dl_dressing_and_undressing",
        "pip_dl_engaging_with_people",
        "pip_dl_making_budgeting_decisions",
        "pip_dl_managing_therapy",
        "pip_dl_managing_toilet_needs",
        "pip_dl_preparing_food",
        "pip_dl_reading_and_understanding",
        "pip_dl_taking_nutrition",
        "pip_dl_washing_and_bathing",
        "pip_m_moving_around",
        "pip_m_planning_and_following_journeys",
        "smi_esa_assessment_phase",
        "student_grant_counted_for_benefits",
        "student_loan_counted_for_benefits",
        "support_for_mortgage_interest_insurance_payments",
        "support_for_mortgage_interest_months_on_benefit",
        "had_targeted_childcare_place",
        "targeted_childcare_first_term",
        "tax_free_childcare_on_adoption_leave",
        "tax_free_childcare_on_carers_leave",
        "tax_free_childcare_on_qualifying_leave",
        "tax_free_childcare_on_shared_parental_leave",
        "tax_free_childcare_qualifying_temporary_absence",
        "tax_free_childcare_self_employment_start_up_period",
        "travel_grant_eligible_expenses",
        "uc_is_adopter_in_first_year",
        "uc_student_income_assessment_periods",
        "uc_is_in_pregnancy_or_post_confinement_period",
        "uc_is_in_startup_period",
        "uc_is_responsible_foster_parent_of_child_under_one",
        "uk_furnished_holiday_let_profit",
        "young_carer_grant_care_weeks",
        "young_carer_grant_carer_benefit_bar",
        "young_carer_grant_last_application",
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
        "cost_of_living_payment_february_2023_award",
        "employment_income_tax_paid",
        "housing_benefit_benefit_cap_grace_period_weeks",
        "uc_benefit_cap_grace_period_months",
        "files_tax_return",
        "has_other_housing_benefit_shared_rate_exemption",
        "housing_benefit_unused_bedrooms",
        "in_plan_2_course_period",
        "new_non_residential_lease_rent_net_present_value",
        "new_residential_lease_rent_net_present_value",
        "ni_pip_supplementary_payment_weeks",
        "pip_dl_activity_points",
        "pip_m_activity_points",
        "sda_overlapping_benefit_weeks",
        "statutory_maternity_pay_earnings_related_weeks",
        "statutory_maternity_pay_later_weeks",
        "statutory_maternity_pay_qualifying_year",
        "statutory_paternity_pay_paid_weeks",
        "statutory_paternity_pay_qualifying_year",
        "student_loan_payroll_deductions",
        "targeted_childcare_earned_income_latest_assessment_period",
        "targeted_childcare_earned_income_second_latest_assessment_period",
        "targeted_childcare_earned_income_third_latest_assessment_period",
        "uc_migration_claim",
        "uc_migration_first_assessment_start",
        "uc_migration_income_deduction",
        "uc_migration_indicative_amount",
        "uc_migration_maximum_amount",
        "uc_migration_total_legacy_amount",
        "tax_credits_previous_year_income",
        "uc_young_adult_housing_costs_excluded",
        "unused_pension_annual_allowance",
        "war_widows_pension_weeks",
    }
)

# Birth-related payments, weeks of pay and property purchases apply only to
# the years entered in a household situation. In survey projections this year's
# recipients and buyers stand for each later year's (#3286, #3268).
HOUSEHOLD_YEAR_SPECIFIC_INPUTS = frozenset(
    {
        "additional_residential_property_purchased",
        "maternity_allowance_reported",
        "maternity_allowance_weeks",
        "non_residential_property_purchased",
        "property_purchased",
        "ssmg_reported",
        "statutory_maternity_pay",
        "statutory_maternity_pay_weeks",
        "statutory_paternity_pay",
        "statutory_paternity_pay_weeks",
    }
)


def stored_total_uprating(tax_benefit_system, name: str) -> str | None:
    """The index that grows a stored household total: its parts' ``uprating``.

    Growing the total like its parts keeps a stored total equal to the sum it
    replaces. ``None`` holds the total flat, as Core holds parts with no
    ``uprating``. Parts that declare different indices raise ``ValueError``.
    """
    indices = {
        tax_benefit_system.variables[part].uprating
        for part in tax_benefit_system.variables[name].adds
    }
    if len(indices) != 1:
        raise ValueError(
            f"The parts of {name} declare different uprating indices: "
            f"{sorted(map(str, indices))}."
        )
    return indices.pop()


def _unmapped_uprating_indices(uprating):
    from policyengine_uk.system import system

    mapped = {variable for variables in uprating.values() for variable in variables}
    return {
        name: variable.uprating
        for name, variable in system.variables.items()
        if variable.uprating is not None
        and name not in mapped
        and name not in DATASET_UPRATING_EXCLUSIONS
        and name not in COUNTRY_UPRATED_INPUTS
    }


COUNCIL_TAX_GROWTH = "gov.economic_assumptions.yoy_growth.obr.council_tax"
SCOTTISH_COUNCIL_TAX_GROWTH_LIMIT = "gov.contrib.scotland.council_tax_growth_limit"
SOCIAL_RENT_GROWTH = "gov.economic_assumptions.yoy_growth.obr.social_rent"
PRIVATE_RENT_GROWTH = "gov.economic_assumptions.yoy_growth.ons.private_rental_prices"
RESIDENTIAL_PROPERTY_INDEX = "gov.economic_assumptions.indices.obr.house_prices"
ENERGY_PRICES = "gov.economic_assumptions.energy_prices"
# The annual energy price index that projects each declared input.
ENERGY_PRICE_SERIES = {
    "electricity_consumption": "electricity",
    "gas_consumption": "gas",
    "domestic_energy_consumption": "electricity_gas_and_solid_fuels",
}
RESIDENTIAL_PROPERTY_INPUTS = (
    "main_residence_value",
    "main_residence_land_value",
    "other_residential_property_value",
    # The let part of other_residential_property_value. One ratio for the
    # part and its total keeps the part within the total in every year.
    "buy_to_let_property_value",
    # The surcharge compares it with the same 2026 bands as the main home.
    "additional_home_value",
)


def _uprating_index_map() -> dict:
    with open(Path(__file__).parent / "uprating_indices.yaml", "r") as f:
        uprating = yaml.safe_load(f)
    # Project stored whole-family assessments together. Situation inputs
    # still default to -1 in any year without a supplied assessment.
    for variables in uprating.values():
        # Keep the overseas component on the same index as its total.
        if (
            "property_income" in variables
            and "overseas_property_income" not in variables
        ):
            variables.append("overseas_property_income")
        if "pension_credit_reported_capital" in variables:
            variables.append("housing_benefit_reported_capital")
    # A projected column already includes each year's increase. For a
    # household entry the pension calculation caps it before applying CPI.
    uprating.setdefault(
        "gov.economic_assumptions.yoy_growth.september_cpi_uprating", []
    ).append("state_pension_increase_in_payment")
    return uprating


def uprating_input_paths() -> list:
    """Every parameter path the dataset uprating reads.

    ``apply_single_year_uprating`` and the functions it calls read these, and
    no other parameters: the growth rates in ``uprating_indices.yaml``, the
    council tax and rent series, published Band D charges, each nation's Band D
    index, the band proportions,
    the Scottish council tax growth limit, the cumulative residential property and population indices,
    the annual energy price indices, the indices of the input variables that
    file leaves out (after ``LEGACY_PROJECTION_END_YEAR``) and the capital
    gains projection's metadata (``CGT_INDEX_PATH``). A path may name a node
    (the regional private rent series), which covers its parameters.
    """
    uprating = _uprating_index_map()
    series = {value for value in _COUNCIL_TAX_GROWTH_SERIES.values() if value}
    water_series = {value for value in _WATER_GROWTH_SERIES.values() if value}
    return sorted(
        set(uprating)
        | {f"{COUNCIL_TAX_GROWTH}.{name}" for name in series}
        | {
            f"gov.local_authorities.council_tax.band_d.{nation}_index"
            for nation in ("england", "scotland", "wales")
        }
        | {f"{WATER_BILLS_GROWTH}.{name}" for name in water_series}
        | {
            SCOTTISH_COUNCIL_TAX_GROWTH_LIMIT,
            "gov.local_authorities.council_tax.band_d.amounts",
            "gov.local_authorities.council_tax.band_ratios",
            "gov.local_authorities.council_tax.disabled_band_reduction",
            SOCIAL_RENT_GROWTH,
            PRIVATE_RENT_GROWTH,
            CGT_INDEX_PATH,
            RESIDENTIAL_PROPERTY_INDEX,
            POPULATION_INDEX,
            f"{ENERGY_PRICES}.calendar_year",
            f"{ENERGY_PRICES}.fiscal_year",
        }
        | set(_unmapped_uprating_indices(uprating).values())
    )


def uprating_input_fingerprint(parameters: ParameterNode) -> str:
    """A digest of the parameter values the dataset uprating reads.

    Two parameter trees with the same fingerprint uprate a dataset
    identically, so an uprated dataset can be shared between them. It covers
    each read parameter's full timeline, the published Band D years, the
    periods a reform names and the capital gains projection's metadata.
    """
    from policyengine_core.parameters import Parameter

    parts = []
    for path in uprating_input_paths():
        try:
            node = parameters.get_child(path)
        except ValueError:
            parts.append((path, None))
            continue
        leaves = (
            [node]
            if isinstance(node, Parameter)
            else [p for p in node.get_descendants() if isinstance(p, Parameter)]
        )
        for leaf in sorted(leaves, key=lambda leaf: leaf.name):
            parts.append(
                (
                    leaf.name,
                    tuple(leaf.metadata.get("published_years", ())),
                    tuple(leaf.metadata.get("assigned_periods", ())),
                    tuple(
                        (entry.instant_str, repr(entry.value))
                        for entry in leaf.values_list
                    ),
                )
            )
        if path == CGT_INDEX_PATH:
            parts.append((path, repr((node.metadata or {}).get("projection"))))
    return hashlib.sha256(repr(parts).encode()).hexdigest()


def extend_single_year_dataset(
    dataset: UKSingleYearDataset,
    tax_benefit_system_parameters: ParameterNode,
    end_year: int | None = None,
) -> UKMultiYearDataset:
    """Project a supplied year to the shared default within any finite CGT span."""
    # A normalized legacy export still projects the original gross amount.
    dataset = legacy_projection_source(dataset)
    # Extend years and uprate
    start_year = int(dataset.time_period)
    if end_year is None:
        projection = tax_benefit_system_parameters.get_child(CGT_INDEX_PATH).metadata[
            "projection"
        ]
        end_year = max(
            start_year,
            min(PROJECTION_END_YEAR, projection.get("end_year", PROJECTION_END_YEAR)),
        )
    datasets = [dataset]
    for year in range(start_year, end_year + 1):
        next_year = dataset.copy()
        next_year.time_period = str(year)
        # The first copy holds the observed year. Only later copies inherit
        # inputs that belong exclusively to that year.
        if year > start_year:
            for table in next_year.tables:
                for name in YEAR_SPECIFIC_INPUTS.union(SPLIT_INPUTS).intersection(
                    table.columns
                ):
                    del table[name]
        datasets.append(next_year)
    multi_year_dataset = UKMultiYearDataset(datasets=datasets)
    return apply_uprating(
        multi_year_dataset,
        tax_benefit_system_parameters=tax_benefit_system_parameters,
        copy=False,
    )


def _release_from_url_cache(singles: list[UKSingleYearDataset]) -> None:
    """Stop caching each URL dataset that shares a table with ``singles``.

    A Simulation caches the dataset it builds for an ``hf://`` or ``gs://``
    source and gives that same object to every Simulation from the source as
    ``Simulation.dataset`` (``_url_dataset_cache``). The cache must hold
    current law's projection, so a dataset about to change in place leaves
    it first. Simulations that already hold the dataset keep it, and the next
    Simulation from the source builds current law's projection again.
    """
    # Read at call time: tests replace the module's cache.
    import policyengine_uk.simulation as simulation_module

    held = {id(table) for single in singles for table in single.tables}
    cache = simulation_module._url_dataset_cache
    for key, cached in list(cache.items()):
        if any(
            id(table) in held
            for year in cached.datasets.values()
            for table in year.tables
        ):
            del cache[key]


def _release_years_from_url_cache(dataset: UKMultiYearDataset) -> None:
    """Stop caching a URL dataset whose years ``dataset`` is about to replace.

    ``reset_uprating`` puts new years in the dataset's own mapping and changes
    no table, so only a cached dataset with that same mapping changes. One that
    shares years or tables with it keeps them, and stays in the cache.
    """
    # Read at call time: tests replace the module's cache.
    import policyengine_uk.simulation as simulation_module

    cache = simulation_module._url_dataset_cache
    for key, cached in list(cache.items()):
        if cached.datasets is dataset.datasets:
            del cache[key]


def _materialize_in_place_enum_tables(
    dataset: UKSingleYearDataset | UKMultiYearDataset,
) -> None:
    """Store decoded enum columns in the tables that uprating changes in place.

    A Simulation keeps each enum column of its dataset as int16 codes and
    lists the column in ``_enum_columns``. The ``person``, ``benunit`` and
    ``household`` properties of such a dataset return decoded copies, so an
    assignment such as ``current_year.household["rent"] = ...`` changes only
    the copy. Decoding the codes into the stored tables, and dropping them from
    ``_enum_columns``, makes those properties return the stored tables. It
    first takes the dataset out of the URL dataset cache
    (``_release_from_url_cache``).
    """
    singles = (
        list(dataset.datasets.values())
        if isinstance(dataset, UKMultiYearDataset)
        else [dataset]
    )
    # Before any table changes, so the URL cache keeps current law's data.
    _release_from_url_cache(singles)
    for single in singles:
        decoded = set()
        for table_name in single.table_names:
            table = getattr(single, f"_{table_name}")
            columns = single._enum_columns.keys() & set(table.columns)
            if columns:
                # The setter also refreshes single.tables.
                setattr(single, table_name, single._decode_enum_df(table))
                decoded |= columns
        # Decode every table before dropping a column from the mapping. A
        # year that align_years without in_place copied shares the original's
        # mapping: Simulation.dataset holds such copies when it was built
        # from an encoded dataset whose years align_years changed. So this
        # assigns a new mapping rather than deleting from it, and the
        # original keeps its codes and the mapping that decodes them.
        if decoded:
            single._enum_columns = {
                column: values
                for column, values in single._enum_columns.items()
                if column not in decoded
            }


def _check_year_labels(
    current_year: UKSingleYearDataset, previous_year: UKSingleYearDataset
) -> None:
    """Refuse a year whose rows the year before cannot supply by index label.

    Uprating stores each column it grows by label as the previous year's
    column, which pandas aligns to the current table's index by label. Where
    the two indexes differ and the previous one repeats a label, pandas
    raises; where the previous one lacks a current label (as pandas looks
    labels up), the row gets NaN and ``validate`` raises. Both happen part
    way through: after the URL cache release, and usually after other writes.
    So this raises ``ValueError``, naming the table and both years, before
    anything changes. It reads the stored tables' indexes, so encoded enum
    columns stay encoded.

    An equal index passes, and so do a subset of the previous labels and the
    same labels in another order where the previous labels are unique. The
    check reads indexes, not columns, so it also refuses a table that holds no
    column grown by label (a benefit unit table of ids alone), which would
    uprate without error. It does not catch every failure after a write:
    writers that write by position can still fail or take other rows' values,
    and an empty current table passes where the previous labels are unique (a
    write by label then gives it the previous labels, NaN in its other
    columns). Where pandas cannot compare the two indexes at all, as with a
    multi-level previous index deeper than the current one, pandas' own error
    propagates from here, before any change. A shallower multi-level previous
    index is compared on the current labels' leading levels, so the check
    passes where those match, and two current rows can then take one previous
    row's value, as before.
    """
    current_period = current_year.time_period
    previous_period = previous_year.time_period
    for table_name in current_year.table_names:
        current = getattr(current_year, f"_{table_name}").index
        previous = getattr(previous_year, f"_{table_name}").index
        if previous.equals(current):
            continue
        if not previous.is_unique:
            reason = (
                f"{previous_period}'s index repeats labels and differs from "
                f"{current_period}'s"
            )
        else:
            missing = int((previous.get_indexer(current) < 0).sum())
            if not missing:
                continue
            reason = (
                f"{missing} of its {len(current)} index labels "
                f"{'is' if missing == 1 else 'are'} not in {previous_period}'s index"
            )
        raise ValueError(
            f"The {table_name} table of {current_period} cannot be uprated from "
            f"the {table_name} table of {previous_period}: {reason}. Uprating "
            "grows each row from the row with its label in the year before."
        )


def apply_uprating(
    dataset: UKMultiYearDataset,
    tax_benefit_system_parameters: ParameterNode = None,
    copy: bool = True,
):
    from policyengine_uk.system import system

    if not isinstance(dataset, UKMultiYearDataset):
        raise TypeError("dataset must be of type UKMultiYearDataset.")

    if copy:
        dataset = dataset.copy()
    # Each year grows from the previous one row by row, so every year's rows
    # must name the same records in the same order. align_years checks every
    # year before it reorders or relabels any, so a refusal leaves the
    # dataset as it was, and afterwards every year holds the first year's
    # index labels.
    align_years(dataset, in_place=True)
    # After align_years every year's index equals the first year's, so this
    # check passes and only backs it up. It reads every year the loop grows
    # before any is decoded or uprated.
    for year in sorted(dataset.datasets)[1:]:
        _check_year_labels(dataset.datasets[year], dataset.datasets[year - 1])
    # Every year then holds names, as a copy does, before any is changed.
    _materialize_in_place_enum_tables(dataset)

    first_year = min(dataset.datasets.keys())
    # Weights that the first year stores grow in every later year. Where a
    # later year stores none, Core carries them forward by population.
    weights_grow = "household_weight" in dataset.datasets[first_year].household
    for year in dataset.datasets.keys():
        if year == first_year:
            continue  # Don't uprate the first year
        current_year = dataset.datasets[year]
        prev_year = dataset.datasets[year - 1]
        apply_single_year_uprating(
            current_year,
            prev_year,
            tax_benefit_system_parameters,
            base_year=first_year,
            weights_grow=weights_grow,
        )
        # Core projects from the supplied observation in one multiplication.
        # Chaining annual stock projections can lose an exact band boundary
        # through intermediate float32 rounding, even with the same index.
        uprate_residential_property(
            current_year, dataset.datasets[first_year], tax_benefit_system_parameters
        )
        uprate_energy(
            current_year, dataset.datasets[first_year], tax_benefit_system_parameters
        )

    return dataset


def apply_single_year_uprating(
    current_year: UKSingleYearDataset,
    previous_year: UKSingleYearDataset,
    parameters: ParameterNode,
    base_year: int | None = None,
    weights_grow: bool | None = None,
):
    # Apply uprating to a single year dataset. base_year is the year the
    # projected data describe (apply_uprating passes the dataset's first
    # year); without it, the previous year is taken as that year. weights_grow
    # is whether that year stores household weights, which the UK totals then
    # grow with; without it, the previous year decides.

    # Before any write, the enum decoding and the URL cache release among
    # them, so a refused year is left as it was.
    _check_year_labels(current_year, previous_year)

    # Writes below go through current_year's table properties.
    _materialize_in_place_enum_tables(current_year)

    projection = parameters.get_child(CGT_INDEX_PATH).metadata["projection"]
    if "base_year" in projection and any(
        variable in previous_year.person.columns for variable in CGT_DATASET_INPUTS
    ):
        source_year = int(previous_year.time_period)
        target_year = int(current_year.time_period)
        if (
            not projection["base_year"]
            <= source_year
            < target_year
            <= projection["end_year"]
        ):
            raise ValueError(
                f"Capital gains projection {projection['name']!r} supports "
                f"{projection['base_year']}–{projection['end_year']}, "
                f"not {source_year}–{target_year}."
            )

    # Extension has already removed inherited year-specific inputs. Any
    # remaining values belong to this year, including after reset_uprating.
    savings_rule = uniform_savings_income_projection(
        [
            previous_year.savings_income_projection,
            current_year.savings_income_projection,
        ]
    )
    if weights_grow is None:
        weights_grow = "household_weight" in previous_year.household
    uprating = _uprating_index_map()
    for index_name, variables in uprating.items():
        if index_name in UK_TOTAL_COLUMN_GROWTH:
            index_rel_change = uk_total_growth_rate(
                parameters,
                index_name,
                current_year.time_period,
                weights_grow,
                weight_stored="household_weight" in current_year.household,
            )
        else:
            index_rel_change = growth_rate(
                parameters, index_name, current_year.time_period, savings_rule
            )
        for variable in variables:
            if variable in YEAR_SPECIFIC_INPUTS:
                continue
            for table_name, df in zip(current_year.table_names, current_year.tables):
                if variable in df.columns:
                    prev_year_value = getattr(previous_year, table_name)[variable]
                    split_bsp = (
                        variable == "bsp_reported"
                        and BEREAVEMENT_SPLIT_INPUTS.issubset(
                            previous_year.person.columns
                        )
                    )
                    current_year_value = (
                        prev_year_value
                        if split_bsp
                        else prev_year_value * (1 + index_rel_change)
                    )
                    getattr(current_year, table_name)[variable] = current_year_value

    if (
        current_year.isa_income_contract["projection"] == "legacy_gross"
        and SAVINGS_INTEREST in current_year.person
    ):
        growth = growth_rate(
            parameters, SAVINGS_INCOME_GROWTH, current_year.time_period, savings_rule
        )
        values = gross_interest(previous_year) * (1 + growth)
        if current_year.isa_income_contract["representation"] == "additive":
            values = values - effective_tax_free(current_year.person)
        current_year.person[SAVINGS_INTEREST] = values

    # New additive ISA receipts use the same dataset rule as ordinary
    # interest. Legacy receipts retain their former unindexed treatment.
    if (
        current_year.isa_income_contract["projection"] == "additive"
        and ISA_INTEREST in current_year.person
    ):
        growth = growth_rate(
            parameters, SAVINGS_INCOME_GROWTH, current_year.time_period, savings_rule
        )
        current_year.person[ISA_INTEREST] = previous_year.person[ISA_INTEREST] * (
            1 + growth
        )

    # Next, apply custom uprating.

    current_year = uprate_energy(current_year, previous_year, parameters)

    # apply_uprating replaces these chained stocks from the original observation.
    current_year = uprate_residential_property(current_year, previous_year, parameters)

    # Council Tax is uprated by OBR forecasts/outturns by country.

    current_year = uprate_council_tax(current_year, previous_year, parameters)

    # Water and sewerage charges are uprated by country.

    current_year = uprate_water_and_sewerage_charges(
        current_year, previous_year, parameters
    )

    # Rent is uprated by OBR forecasts/outturns by region.

    current_year = uprate_rent(current_year, previous_year, parameters)

    current_year = uprate_student_loan_plans(
        current_year, previous_year, parameters, base_year=base_year
    )

    # Stored arrays take precedence over Core's variable-level uprating.
    # Reproduce the index growth Core used after the old dataset horizon for
    # inputs missing from the projection map (_unmapped_uprating_indices).
    if int(current_year.time_period) > LEGACY_PROJECTION_END_YEAR:
        for variable, index_name in _unmapped_uprating_indices(uprating).items():
            # Handled above for new additive data; deliberately unchanged for
            # legacy gross data, whose exemption never had this new index.
            if variable == ISA_INTEREST or variable in YEAR_SPECIFIC_INPUTS:
                continue
            for table_name in current_year.table_names:
                table = getattr(current_year, table_name)
                if variable in table.columns:
                    index = parameters.get_child(index_name)
                    previous_index = _uprating_index_value(
                        index, f"{previous_year.time_period}-01-01"
                    )
                    current_index = _uprating_index_value(
                        index, f"{current_year.time_period}-01-01"
                    )
                    # Use Core's treatment of missing, zero and explicitly
                    # terminated indices as well as its cumulative ratio.
                    ratio = (
                        current_index / previous_index
                        if previous_index not in (None, 0) and current_index is not None
                        else 1
                    )
                    table[variable] = (
                        getattr(previous_year, table_name)[variable] * ratio
                    )

    current_year.validate()

    return current_year


def uprate_energy(
    current_year: UKSingleYearDataset,
    observed_year: UKSingleYearDataset,
    parameters: ParameterNode,
) -> UKSingleYearDataset:
    """Project declared energy spending with the energy price indices.

    Each input moves by its fuel's index (``ENERGY_PRICE_SERIES``) from the
    period its prices describe (the calendar or fiscal year index, by the
    declared basis) to the projected fiscal year. The indices hold VAT at the
    rate the inputs assume, so the spending carries no VAT change, and the
    VAT formulas apply the rate in force. An undeclared basis holds the
    amounts flat.
    """
    basis = observed_year.energy_price_basis
    variables = [
        name
        for name in DECLARED_ENERGY_INPUTS
        if name in observed_year.household.columns
        and name in current_year.household.columns
    ]
    if basis is None or not variables:
        for variable in variables:
            current_year.household[variable] = observed_year.household[
                variable
            ].to_numpy()
        current_year.energy_price_basis = basis
        return current_year
    source_instant = f"{basis['period_value']:04d}-01-01"
    target_instant = f"{int(current_year.time_period):04d}-01-01"
    # Check every ratio before changing any amount.
    ratios = {
        variable: _energy_price_ratio(
            parameters,
            f"{ENERGY_PRICES}.{basis['period_type']}.{ENERGY_PRICE_SERIES[variable]}",
            source_instant,
            f"{ENERGY_PRICES}.fiscal_year.{ENERGY_PRICE_SERIES[variable]}",
            target_instant,
        )
        for variable in variables
    }
    for variable, ratio in ratios.items():
        current_year.household[variable] = (
            observed_year.household[variable].to_numpy() * ratio
        )
    current_year.energy_price_basis = {
        "period_type": "fiscal_year",
        "period_value": int(current_year.time_period),
    }
    return current_year


def _energy_price_ratio(
    parameters: ParameterNode,
    source_path: str,
    source_instant: str,
    target_path: str,
    target_instant: str,
) -> float:
    """Target index level over source level.

    Each instant must be on or after its index's first stated value; after the
    last, the last value holds, as in Core's variable uprating.
    """
    levels = []
    for path, instant in ((source_path, source_instant), (target_path, target_instant)):
        index = parameters.get_child(path)
        stated = [
            entry.instant_str
            for entry in getattr(index, "values_list", [])
            if entry.value is not None
        ]
        if not stated:
            raise ValueError(
                f"Energy price index {path!r} has no values; the projection "
                f"needs {instant}."
            )
        if instant < min(stated):
            raise ValueError(
                f"Energy price index {path!r} starts at {min(stated)}; the "
                f"projection needs {instant}."
            )
        levels.append(_uprating_index_value(index, instant))
    source, target = levels
    if not source > 0:
        raise ValueError(
            f"Energy price index {source_path!r} is {source} at {source_instant}."
        )
    return target / source


def uprate_residential_property(
    current_year: UKSingleYearDataset,
    previous_year: UKSingleYearDataset,
    parameters: ParameterNode,
):
    """Keep residential stocks on Core and HVCTS's cumulative HPI basis.

    Cumulative index levels are rounded when generated. Use one ratio from
    the supplied observation, at the variable's Core storage precision, so
    forward projection and inverse band conversion share the same basis.
    """
    from policyengine_uk.system import system

    assets = [
        name
        for name in RESIDENTIAL_PROPERTY_INPUTS
        if name in current_year.household.columns
    ]
    if not assets:
        return current_year
    index = parameters.get_child(RESIDENTIAL_PROPERTY_INDEX)
    previous_index = _uprating_index_value(index, f"{previous_year.time_period}-01-01")
    current_index = _uprating_index_value(index, f"{current_year.time_period}-01-01")
    # Preserve Core's handling of missing, zero and terminated indices.
    ratio = (
        current_index / previous_index
        if previous_index not in (None, 0) and current_index is not None
        else 1
    )
    for asset in assets:
        observed = previous_year.household[asset].to_numpy(
            dtype=system.variables[asset].dtype
        )
        current_year.household[asset] = observed * ratio
    # The surcharge must project its thresholds from the same observation.
    current_year.household.attrs["residential_property_source_year"] = int(
        previous_year.time_period
    )
    return current_year


def household_weight_growth_path(uprating: dict | None = None) -> str:
    """The growth series that projects household weights.

    The one ``uprating_indices.yaml`` lists ``household_weight`` under.
    """
    uprating = _uprating_index_map() if uprating is None else uprating
    paths = [path for path, names in uprating.items() if "household_weight" in names]
    if len(paths) != 1:
        raise ValueError(
            "uprating_indices.yaml must list household_weight under exactly one "
            f"growth series, not {paths}"
        )
    return paths[0]


def _national_bill_factors(parameters, date, limit_date, weight_path):
    """Annual bill growth factors for stored bills and local Band D projections.

    Without a ``limit_date`` no Scottish cap applies.
    """
    # Each country's series generally measures growth in council tax receipts, the
    # Band D level times the tax base, the number of Band D equivalent
    # dwellings. Household weights grow too, by their own series, so each bill
    # grows by receipts growth net of the weights' growth. A country's
    # weighted total then grows by its receipts growth. Growing the bills by
    # receipts growth counted the growth in households twice (#2067).
    # The Scottish inputs for 2025 and 2026 include weight growth so that
    # dividing it out gives the published Band D bill growth.

    council_tax = parameters.gov.economic_assumptions.yoy_growth.obr.council_tax
    weight_growth = parameters.get_child(weight_path)(date)
    factors = {
        nation: (1 + council_tax.get_child(nation)(date)) / (1 + weight_growth)
        for nation in ("england", "scotland", "wales")
    }
    if limit_date is None:
        return factors
    limit = parameters.get_child(SCOTTISH_COUNCIL_TAX_GROWTH_LIMIT)(limit_date)
    factors["scotland"] = _limited_scottish_factor(factors["scotland"], limit)
    return factors


def _limited_scottish_factor(factor, limit):
    if not limit.in_effect:
        return factor
    cap = limit.maximum_bill_growth
    return 1.0 if cap == 0 else np.minimum(factor, 1 + cap)


def council_tax_bill_factors(parameters: ParameterNode, year) -> dict[str, float]:
    factors = _national_bill_factors(
        parameters, year, f"{year}-04-01", household_weight_growth_path()
    )
    return {
        region: 1.0 if nation is None else factors[nation]
        for region, nation in _COUNCIL_TAX_GROWTH_SERIES.items()
    }


# Band D charges belong to the billing authority, even when a household
# supplies no region. The other authorities with published charges are English.
_SCOTTISH_COUNCILS = frozenset(
    """
    ABERDEEN_CITY ABERDEENSHIRE ANGUS ARGYLL_AND_BUTE CITY_OF_EDINBURGH
    CLACKMANNANSHIRE DUMFRIES_AND_GALLOWAY DUNDEE_CITY EAST_AYRSHIRE
    EAST_DUNBARTONSHIRE EAST_LOTHIAN EAST_RENFREWSHIRE FALKIRK FIFE
    GLASGOW_CITY HIGHLAND INVERCLYDE MIDLOTHIAN MORAY NA_H_EILEANAN_SIAR
    NORTH_AYRSHIRE NORTH_LANARKSHIRE ORKNEY_ISLANDS PERTH_AND_KINROSS
    RENFREWSHIRE SCOTTISH_BORDERS SHETLAND_ISLANDS SOUTH_AYRSHIRE
    SOUTH_LANARKSHIRE STIRLING WEST_DUNBARTONSHIRE WEST_LOTHIAN
    """.split()
)
_WELSH_COUNCILS = frozenset(
    """
    BLAENAU_GWENT BRIDGEND CAERPHILLY CARDIFF CARMARTHENSHIRE CEREDIGION
    CONWY DENBIGHSHIRE FLINTSHIRE GWYNEDD ISLE_OF_ANGLESEY MERTHYR_TYDFIL
    MONMOUTHSHIRE NEATH_PORT_TALBOT NEWPORT PEMBROKESHIRE POWYS
    RHONDDA_CYNON_TAF SWANSEA TORFAEN VALE_OF_GLAMORGAN WREXHAM
    """.split()
)


def _council_nation(name) -> str:
    if name in _SCOTTISH_COUNCILS:
        return "scotland"
    return "wales" if name in _WELSH_COUNCILS else "england"


def _last_published_year(charge: Parameter) -> int:
    """The first fiscal year whose 30 April value is the latest published charge."""
    last = charge.values_list[0].instant_str
    return int(last[:4]) + (last[5:] > "04-30")


def record_publications(charge: Parameter):
    """Keep the original observations separate from dated edits and forecasts."""
    if "published_years" in charge.metadata:
        return
    charge.metadata["published_years"] = [
        int(v.instant_str[:4]) + (v.instant_str[5:] > "04-30")
        for v in charge.values_list
        if v.value is not None
    ]
    if (
        charge.name.split(".")[-1] in _SCOTTISH_COUNCILS
        and charge.values_list[-1].instant_str == "2022-01-01"
    ):
        charge.metadata.setdefault("backdated_value", charge("2025"))


def add_council_tax_indices(parameters: ParameterNode) -> ParameterNode:
    """Index published Band D charges through the economic forecast horizon."""
    band_d = parameters.gov.local_authorities.council_tax.band_d
    weight_path = household_weight_growth_path()
    horizon = growth_horizon(parameters.gov.economic_assumptions.yoy_growth)
    last_published = {
        name: _last_published_year(charge)
        for name, charge in band_d.amounts.children.items()
    }
    # The index has to hold the last published year of every authority.
    first = min(last_published.values())
    indices = {
        nation: {f"{first}-01-01": 1.0} for nation in ("england", "scotland", "wales")
    }
    zero_from = {}
    for year in range(first + 1, horizon + 1):
        # Before annualisation the year's rates are those on 30 April.
        date = f"{year}-04-30"
        factors = _national_bill_factors(parameters, date, date, weight_path)
        for nation, values in indices.items():
            if nation in zero_from:
                continue
            index = values[f"{year - 1}-01-01"] * factors[nation]
            if index == 0:
                zero_from[nation] = year
            else:
                values[f"{year}-01-01"] = index
    for nation, values in indices.items():
        name = f"{nation}_index"
        band_d.add_child(
            name,
            Parameter(
                f"{band_d.name}.{name}",
                data={
                    "values": values,
                    "metadata": {"label": f"{nation.title()} Band D bill index"},
                },
            ),
        )

    for name, charge in band_d.amounts.children.items():
        record_publications(charge)
        nation = _council_nation(name)
        # Base mode rounds half pennies up and never compounds rounded bills.
        uprating = {
            "parameter": f"{band_d.name}.{nation}_index",
            "base": {"period": f"{last_published[name]}-04-30"},
            "rounding": {"type": "nearest", "interval": 0.01},
        }
        if nation not in zero_from:
            charge.metadata["uprating"] = uprating
            continue
        # Base mode requires positive indices. Project the positive years
        # now, then carry zero forward without overwriting a publication.
        uprate_parameter_from_base(charge, parameters, uprating)
        start = max(zero_from[nation], last_published[name] + 1)
        charge.update(start=f"{start}-01-01", value=0)
    for nation, year in zero_from.items():
        band_d.get_child(f"{nation}_index").update(start=f"{year}-01-01", value=0)
    return parameters


def _reform_names_charge(parameters, name, year):
    """Whether a reform sets a positive charge for this year.

    A dated reform records the dates it covers. A charge changed directly in
    a built tree, as `Scenario.apply` does, leaves no record, also where a
    dated reform covers another year. It counts where
    it isn't the original charge, grown by the tree's own council tax index
    after the last publication and rounded to the penny.
    """
    band_d = parameters.gov.local_authorities.council_tax.band_d
    charge = band_d.amounts.children[name]
    value = charge(str(year)) or 0
    if value <= 0:
        return False
    day = f"{year}-04-30"
    periods = charge.metadata.get("assigned_periods", ())
    if any(start <= day <= stop for start, stop in periods):
        return True
    published = charge.metadata.get("published_years", ())
    baseline = parameters.children.get("baseline")
    if not published or baseline is None:
        return False
    amounts = baseline.gov.local_authorities.council_tax.band_d.amounts
    last = max(published)
    expected = amounts.children[name](str(min(year, last))) or 0
    if year > last:
        index = band_d.get_child(f"{_council_nation(name)}_index")
        start = index(str(last))
        expected = expected * index(str(year)) / start if start else 0
    return abs(value - expected) > 0.0051


def _named_councils(parameters, councils, year):
    amounts = parameters.gov.local_authorities.council_tax.band_d.amounts
    return councils.isin(
        [
            name
            for name in councils.unique()
            if name in amounts.children and _reform_names_charge(parameters, name, year)
        ]
    )


def _forecast_charge(parameters, charge, last, year, capped):
    """The council's published charge, grown to a forecast year.

    The tree holds these charges from when it was built. Work one out again
    where a reform changed the growth rates afterwards, from the published
    charge, since a reform may have named another for that year alone. A cap
    limits a home's own bill, so the charge it moves to is taken without one.
    """
    name = charge.name.split(".")[-1]
    nation = _council_nation(name)
    index = parameters.get_child(
        f"gov.local_authorities.council_tax.band_d.{nation}_index"
    )
    start, stop = index(str(last)), index(str(year))
    weight_path = household_weight_growth_path()
    growth = 1.0
    for step in range(last + 1, year + 1):
        growth *= _national_bill_factors(
            parameters, str(step), f"{step}-04-01" if capped else None, weight_path
        )[nation]
    if not start or np.isclose(growth, stop / start, rtol=1e-9, atol=0):
        return charge(str(year))
    original = parameters.children.get("baseline", parameters)
    amounts = original.gov.local_authorities.council_tax.band_d.amounts
    return round(amounts.children[name](str(last)) * growth, 2)


def _local_charges(parameters, councils, year, with_forecast, arrived=None):
    """Each council's charge, where it is published or a reform names it.

    The forecast counts too beside a year whose charge a reform names, since
    the bill moves to the named charge and back from it, and for a home that
    moves, since it owes the new council's charge (LGFA 1992 s 78).
    ``arrived`` marks the homes that moved there this year.
    """
    amounts = parameters.gov.local_authorities.council_tax.band_d.amounts
    known, forecast, uncapped = {}, {}, {}
    for name in councils.unique():
        charge = amounts.children.get(name)
        if charge is None:
            continue
        published = charge.metadata.get("published_years", ())
        if year in published or _reform_names_charge(parameters, name, year):
            known[name] = charge(str(year))
        elif published and year > max(published):
            last = max(published)
            forecast[name] = _forecast_charge(parameters, charge, last, year, True)
            if arrived is not None and (arrived & (councils == name)).any():
                uncapped[name] = _forecast_charge(parameters, charge, last, year, False)
    charges = councils.map(known).astype(float)
    grown = councils.map(forecast).astype(float)
    if uncapped:
        grown = grown.mask(arrived, councils.map(uncapped).astype(float))
    return charges.where(charges.notna() | ~with_forecast, grown)


def _bill_follows_charge(parameters, councils, bands, reduced, bills, year, slack):
    """Whether a bill is close to the council's charge for its band, whole or
    with a discount of a quarter or a half (LGFA 1992 s 79). ``slack`` is the
    relative distance allowed."""
    amounts = parameters.gov.local_authorities.council_tax.band_d.amounts
    charge = councils.map(
        {name: amounts.children[name](str(year)) for name in councils.unique()}
    ).astype(float)
    nation = pd.Series("scotland", index=councils.index)
    whole = charge * _band_proportions(parameters, nation, bands, reduced, year)
    shares = bills / whole
    return sum((shares - part).abs() < part * slack for part in (1, 0.75, 0.5)) > 0


def _band_proportions(parameters, nations, bands, reduced, year):
    """Each home's statutory share of Band D, missing for an unknown band.

    The disabled band reduction charges the band below, and five ninths of
    Band D in band A (reg 4 of SI 1992/554 and of SI 1992/1335)."""
    council_tax = parameters.gov.local_authorities.council_tax
    ratios = council_tax.band_ratios
    date = f"{year}-04-30"
    shares = pd.Series(np.nan, index=bands.index)
    for nation in ("england", "scotland", "wales"):
        rows = nations == nation
        if rows.any():
            table = {
                name: share(date)
                for name, share in sorted(ratios.children[nation].children.items())
            }
            below_a = council_tax.disabled_band_reduction.band_a_ratio(date)
            below = dict(zip(table, [below_a * table["D"], *table.values()]))
            shares[rows] = np.where(
                reduced[rows], bands[rows].map(below), bands[rows].map(table)
            ).astype(float)
    return shares


def uprate_council_tax(
    current_year: UKSingleYearDataset,
    previous_year: UKSingleYearDataset,
    parameters: ParameterNode,
):
    region = pd.Series(np.asarray(current_year.household["region"]).astype(str))
    unrecognised = set(region) - set(_COUNCIL_TAX_GROWTH_SERIES)
    if unrecognised:
        raise ValueError(
            "Cannot uprate council tax for unrecognised regions: "
            f"{sorted(unrecognised)}"
        )
    factors = region.map(
        council_tax_bill_factors(parameters, current_year.time_period)
    ).to_numpy(copy=True)
    suspended = pd.Series(False, index=region.index)
    previous_basis = getattr(previous_year, "_council_tax_basis", None)
    previous_off_charge = getattr(previous_year, "_council_tax_off_charge", None)
    off_charge = pd.Series(False, index=region.index)
    # What a home would pay without the limits so far, relative to its bill.
    held = pd.Series(
        getattr(previous_year, "_council_tax_held", np.ones(len(region))),
        index=region.index,
    )
    if "local_authority" in current_year.household:
        # Use the ratio, not the level, to preserve the stored bill's band
        # and discounts. A projected or backdated charge is not an observation.
        year = int(current_year.time_period)
        councils = pd.Series(np.asarray(current_year.household["local_authority"]))
        scottish = (region == "SCOTLAND") & councils.isin(_SCOTTISH_COUNCILS)
        # A single shared council column describes both years. An explicit
        # missing value in an earlier column keeps national growth.
        earlier = pd.Series(
            np.asarray(previous_year.household.get("local_authority", councils))
        )
        old_region = pd.Series(
            np.asarray(previous_year.household.get("region", region))
        )
        if "local_authority" not in previous_year.household:
            # A home that arrived from elsewhere wasn't in this council before.
            earlier = earlier.mask(old_region != "SCOTLAND")
        # Maidstone is also the authority default for homes outside England.
        earlier = earlier.mask(
            (earlier == "MAIDSTONE") & ~old_region.isin(_ENGLAND_REGIONS)
        )
        amounts = parameters.gov.local_authorities.council_tax.band_d.amounts
        moved = (earlier != councils)[scottish]
        from_named = moved | _named_councils(parameters, earlier[scottish], year - 1)
        to_named = moved | _named_councils(parameters, councils[scottish], year)
        before = _local_charges(parameters, earlier[scottish], year - 1, to_named)
        after = _local_charges(parameters, councils[scottish], year, from_named, moved)
        if previous_off_charge is not None:
            # The bill never followed this charge, so it can't be a share of it.
            before = before.mask(previous_off_charge[scottish.to_numpy()])
        limit = parameters.get_child(SCOTTISH_COUNCIL_TAX_GROWTH_LIMIT)(f"{year}-04-01")
        frozen = limit.in_effect and limit.maximum_bill_growth == 0
        # LGFA 1992 ss 74 and 78: a nil charge belongs to its own year.
        # Grow the last payable bill through that year using the original
        # charge. Only the amount shown for the year is zero.
        nil = {
            name
            for name in councils[scottish].unique()
            if name in amounts.children and amounts.children[name](str(year)) == 0
        }
        if not frozen:
            suspended |= scottish & councils.isin(nil)
        if (before == 0).any() or (after == 0).any():
            original = parameters.baseline
            before = before.mask(
                before == 0,
                _local_charges(original, earlier[scottish], year - 1, to_named),
            )
            # A forecast that growth has brought to nil stays nil.
            after = after.mask(
                (after == 0) & councils[scottish].isin(nil),
                _local_charges(original, councils[scottish], year, from_named),
            )
        local = (before > 0) & after.notna()
        # Without the earlier year's charge a bill keeps national growth, also
        # into a year whose charge a reform names.
        named = _named_councils(parameters, councils[scottish], year)
        off_charge.loc[scottish] = named & ~local
        valid = local | earlier[scottish].isin(amounts.children)
        if valid.any():
            rows = valid.index[valid]
            ratios = (after[valid] / before[valid]).where(local, factors[rows])
            if "council_tax_band" in current_year.household:
                # Sections 5 and 74 of the 1992 Act set other proportions in
                # bands E to H, and a move can change the band.
                band = pd.Series(np.asarray(current_year.household["council_tax_band"]))
                old_band = pd.Series(
                    np.asarray(previous_year.household.get("council_tax_band", band))
                )
                flag = "has_council_tax_disabled_band_reduction"
                none = pd.Series(False, index=band.index)
                # A reduction goes on until a later year says otherwise.
                kept = previous_year.household.get(flag, none)
                reduced = pd.Series(np.asarray(current_year.household.get(flag, kept)))
                old_reduced = pd.Series(
                    np.asarray(previous_year.household.get(flag, reduced))
                )
                # The council tells the nation, also where no region is entered.
                nation = pd.Series(
                    np.select(
                        [
                            earlier.isin(_SCOTTISH_COUNCILS),
                            earlier.isin(_WELSH_COUNCILS),
                        ],
                        ["scotland", "wales"],
                        default="england",
                    ),
                    index=band.index,
                )
                now = _band_proportions(
                    parameters,
                    pd.Series("scotland", index=rows),
                    band[rows],
                    reduced[rows].fillna(False).astype(bool),
                    year,
                )
                then = _band_proportions(
                    parameters,
                    nation[rows],
                    old_band[rows],
                    old_reduced[rows].fillna(False).astype(bool),
                    year - 1,
                )
                suspended.loc[rows] |= now.eq(0)
                # On national growth steps apply the band step for reforms.
                # Leave current-law bills (including the 2017 change) alone.
                projected = ~local.loc[rows]
                if projected.any() or now.eq(0).any() or then.eq(0).any():
                    base_now = _band_proportions(
                        parameters.baseline,
                        pd.Series("scotland", index=rows),
                        band[rows],
                        reduced[rows].fillna(False).astype(bool),
                        year,
                    )
                    base_then = _band_proportions(
                        parameters.baseline,
                        nation[rows],
                        old_band[rows],
                        old_reduced[rows].fillna(False).astype(bool),
                        year - 1,
                    )
                    unchanged = projected & now.eq(base_now) & then.eq(base_then)
                    now = now.mask(now == 0, base_now).mask(unchanged)
                    then = then.mask(then == 0, base_then)
                ratios = ratios * (now / then.where(then > 0)).fillna(1)
            # A freeze holds the bill. A cap limits the increase from the
            # last payable bill, never the growth of a hypothetical bill.
            if previous_basis is not None:
                ratios *= previous_basis[2][rows]
            if frozen:
                suspended.loc[rows] = False
            # A limit lowers the later bills of a home that stays. Another
            # council's charge, or one that a reform names, is due in full.
            anew = (from_named | to_named)[rows] & local[rows]
            ratios = ratios * held[rows].where(anew, 1)
            held[rows] = held[rows].mask(anew, 1)
            limited = _limited_scottish_factor(ratios, limit)
            known = local[rows] & ~suspended[rows]
            held[rows] *= (ratios / limited).where(known, 1)
            factors[rows] = ratios.where(suspended[rows], limited)

    if off_charge.any() and "council_tax_band" in current_year.household:
        # A bill that came close to the named charge all the same, as in a
        # freeze, is a share of it.
        rows = off_charge.index[off_charge & ~suspended]
        observed = previous_year.household["council_tax"]
        if previous_basis is not None:
            observed = previous_basis[0]
        reduced = current_year.household.get(
            "has_council_tax_disabled_band_reduction",
            pd.Series(False, index=current_year.household.index),
        )
        off_charge.loc[rows] = ~_bill_follows_charge(
            parameters,
            councils[rows],
            pd.Series(np.asarray(current_year.household["council_tax_band"]))[rows],
            pd.Series(np.asarray(reduced))[rows].fillna(False).astype(bool),
            pd.Series(np.asarray(observed) * factors)[rows],
            year,
            0.15 if limit.in_effect else 0.01,
        )
    if off_charge.any():
        current_year._council_tax_off_charge = off_charge.to_numpy()
    elif hasattr(current_year, "_council_tax_off_charge"):
        del current_year._council_tax_off_charge
    if (held != 1).any():
        current_year._council_tax_held = held.to_numpy()
    elif hasattr(current_year, "_council_tax_held"):
        del current_year._council_tax_held

    # Projection state only. Replaying from the observed tables reconstructs
    # it, and a zero observation never acquires a positive bill.
    bills = previous_year.household["council_tax"]
    if previous_basis is not None:
        bills = previous_basis[0]
    if suspended.any():
        # Carry the last bill and reports unchanged, accumulating the steps
        # between their council, band and reduction and the next payable year.
        deferred = np.where(suspended, factors, 1.0)
        factors[suspended.to_numpy()] = 1.0
    bills = bills * factors
    reports = None
    current_year.household["council_tax"] = bills
    if (
        "council_tax_benefit_reported" in previous_year.person.columns
        and "council_tax_benefit_reported" in current_year.person.columns
    ):
        # Keep reported reductions at the same share of their household bill.
        household_factors = pd.Series(
            factors, index=current_year.household["household_id"]
        )
        person_factors = previous_year.person["person_household_id"].map(
            household_factors
        )
        person = current_year.person.copy()
        reports = previous_year.person["council_tax_benefit_reported"].to_numpy()
        if previous_basis is not None and previous_basis[1] is not None:
            reports = previous_basis[1]
        reports = reports * person_factors.to_numpy()
        person["council_tax_benefit_reported"] = reports
        if suspended.any():
            ids = current_year.household["household_id"][suspended.to_numpy()]
            person.loc[
                person.person_household_id.isin(ids), "council_tax_benefit_reported"
            ] = 0
        current_year.person = person
    if suspended.any():
        current_year._council_tax_basis = (bills, reports, deferred)
        current_year.household.loc[suspended.to_numpy(), "council_tax"] = 0
    elif hasattr(current_year, "_council_tax_basis"):
        del current_year._council_tax_basis
    return current_year


def uprate_water_and_sewerage_charges(
    current_year: UKSingleYearDataset,
    previous_year: UKSingleYearDataset,
    parameters: ParameterNode,
):
    # Uprate water and sewerage charges for a single year dataset, by country.

    if "water_and_sewerage_charges" not in previous_year.household.columns:
        return current_year
    region = pd.Series(np.asarray(current_year.household["region"]).astype(str))
    unrecognised = set(region) - set(_WATER_GROWTH_SERIES)
    if unrecognised:
        raise ValueError(
            "Cannot uprate water and sewerage charges for unrecognised regions: "
            f"{sorted(unrecognised)}"
        )
    growth_by_region = {}
    for name, series in _WATER_GROWTH_SERIES.items():
        rate = (
            None
            if series is None
            else parameters.get_child(f"{WATER_BILLS_GROWTH}.{series}")(
                current_year.time_period
            )
        )
        growth_by_region[name] = 0.0 if rate is None else rate
    growth_rates = region.map(growth_by_region).to_numpy()

    current_year.household["water_and_sewerage_charges"] = previous_year.household[
        "water_and_sewerage_charges"
    ] * (1 + growth_rates)
    return current_year


def uprate_rent(
    current_year: UKSingleYearDataset,
    previous_year: UKSingleYearDataset,
    parameters: ParameterNode,
):
    # Uprate rent for a single year dataset.
    is_private_rented = current_year.household["tenure_type"] == "RENT_PRIVATELY"
    region = current_year.household["region"]
    prev_rent = previous_year.household["rent"]
    growth = parameters.gov.economic_assumptions.yoy_growth
    year = int(current_year.time_period)
    social_rent_growth = growth.obr.social_rent(year)

    if year < 2022:
        logging.warning(
            "Rent uprating is not supported for years before 2022. Not applying uprating."
        )
        pass
    else:
        # Region.UNKNOWN has no regional index of its own, so those households
        # take the UK-wide one.
        region_index = np.array(region.values.astype(str))
        region_index = np.where(
            region_index == "UNKNOWN", "UNITED_KINGDOM", region_index
        )
        private_rent_growth = growth.ons.private_rental_prices(year)[region_index]
        current_year.household["rent"] = np.where(
            is_private_rented,
            prev_rent * (1 + private_rent_growth),
            prev_rent * (1 + social_rent_growth),
        )

    return current_year


def stored_student_loan_take_up(person: pd.DataFrame) -> np.ndarray | None:
    """The dataset's stored ``would_claim_student_loan`` for each row of
    ``person``, or None where the dataset does not supply the column.

    Raises if a value is missing or is not a boolean or the integer 0 or 1:
    cast to a boolean, a missing value would read as True.
    """
    if STUDENT_LOAN_TAKE_UP not in person.columns:
        return None
    values = person[STUDENT_LOAN_TAKE_UP]
    check_boolean_input(STUDENT_LOAN_TAKE_UP, values)
    return np.asarray(values, dtype=bool)


def uprate_student_loan_plans(
    current_year: UKSingleYearDataset,
    previous_year: UKSingleYearDataset,
    parameters: ParameterNode,
    base_year: int | None = None,
) -> UKSingleYearDataset:
    """Retain observed student loan plans and add new entrants.

    Existing holders keep their recorded plan and the repayment amount passed
    to this helper. Course, funding and first-repayment dates are unavailable,
    so age and current residence cannot establish a different plan or a
    cancellation date. The enclosing uprating separately grows stored
    repayments with average earnings, which this helper does not change.

    Retaining recorded plans also leaves future cohort transitions from
    Plan 1 to Plan 2 in England and Wales at the 2012 intake, and from Plan 2
    to Plan 5 in England at the 2023 intake, unimplemented. Vahid Ahmadi's
    25 October 2026 review audit used enhanced_frs_2024_25 at revision
    2526edbb and the age-18 intake proxy. Among 7.14m recorded Plan 2 holders,
    it counted 0.53m in England whose proxy intake reached 2023 in 2026,
    1.57m in 2028 and 2.99m in 2031. Among 1.52m recorded Plan 1 holders,
    it counted none in England and Wales whose proxy intake reached 2012
    in 2025, 0.30m in 2028 and 0.68m in 2031. These approximate counts
    describe that reviewer's dataset audit; this change does not reproduce
    the audit or establish national population accuracy or revenue effects.
    See the audit and accepted follow-up scope:
    https://github.com/PolicyEngine/policyengine-uk/pull/2650#issuecomment-6396818516
    https://github.com/PolicyEngine/policyengine-uk/pull/2650#issuecomment-6397144626
    Date-aware cohort and cancellation work remains open under issue 2636.

    Projected datasets copy the base year with ages fixed. Each year's plans
    therefore start from that copy, not accumulated prior-year plan state.
    base_year is the year the data describe; without it, the previous year is
    taken as that year. This fallback can retain older plans too long and
    changes the future plan mix; it does not model exact cancellation dates.

    New entrants use the existing intake-at-18 approximation, year - age + 18,
    to extend the base year's age bands and add England's Plan 5 intakes.
    We use highest_education == TERTIARY as the signal for who is a graduate,
    then apply a flat take-up probability. Each person's take-up draw is keyed
    on person_id, so the same people take up a loan in every year and in any
    row order.

    New holders follow the funding nation's undergraduate repayment plan.
    Funding agency is unavailable in the dataset, so current household
    region proxies for it: England, Wales, SAAS for Scotland, and Student
    Finance NI for Northern Ireland. This cannot identify cross-border
    movers. An unknown region leaves the plan unchanged. See
    https://www.gov.uk/repaying-your-student-loan/which-repayment-plan-you-are-on.
    """
    # Skip if required columns don't exist yet (e.g., during
    # initial dataset creation before imputation runs)
    required = ("student_loan_plan", "highest_education", "person_id")
    if any(col not in current_year.person.columns for col in required):
        return current_year

    year = int(current_year.time_period)
    if base_year is None:
        base_year = int(previous_year.time_period)

    person = current_year.person.copy()
    household = current_year.household[["household_id", "region"]].copy()

    # Join region onto person via person_household_id.
    person = person.merge(
        household.rename(columns={"household_id": "person_household_id"}),
        on="person_household_id",
        how="left",
    )

    age = person["age"].values.astype(int)
    base_plan = person["student_loan_plan"].values.copy().astype(str)
    region = person["region"].values.astype(str)
    highest_ed = person["highest_education"].values.astype(str)

    uni_start_year = year - age + 18
    is_england = np.isin(region, list(_ENGLAND_REGIONS))
    is_wales = region == "WALES"
    is_scotland = region == "SCOTLAND"
    is_northern_ireland = region == "NORTHERN_IRELAND"
    is_tertiary = highest_ed == "TERTIARY"

    # England introduced Plan 5 in 2023; Wales kept Plan 2. SAAS and
    # Student Finance NI use Plans 4 and 1 respectively for all intakes.
    # Current residence is the funding-nation proxy described above.
    new_borrower_plan = np.select(
        [
            is_scotland,
            is_northern_ireland,
            is_england & (uni_start_year >= _PLAN5_FIRST_UNI_START),
            (is_england | is_wales) & (uni_start_year >= _PLAN2_FIRST_UNI_START),
            is_england | is_wales,
        ],
        ["PLAN_4", "PLAN_1", "PLAN_5", "PLAN_2", "PLAN_1"],
        default="NONE",
    )

    # Initialize output arrays
    new_plan = base_plan.copy()
    repayments = person["student_loan_repayments"].values.copy()

    # Whether each person takes up a loan as a new borrower: the dataset's
    # stored decision where it supplies one, else one draw per person, the
    # same in every year, below the take-up rate.
    would_claim = stored_student_loan_take_up(person)
    if would_claim is None:
        draws = splitmix64_uniform(
            person["person_id"].values, salt=_STUDENT_LOAN_DRAW_SALT
        )
        would_claim = draws < _GRADUATE_LOAN_TAKE_UP

    # Helper to assign plans to eligible people
    def assign_new_borrowers(mask):
        """Assign the funding-nation plan to new borrowers who take it up."""
        sampled = mask & would_claim & (new_borrower_plan != "NONE")
        new_plan[sampled] = new_borrower_plan[sampled]
        repayments[sampled] = 0.0

    # === Step 1: Retain observed loan holders ===
    # Missing course and repayment dates do not establish a new plan or a
    # cancellation. The initialized arrays retain each recorded non-NONE
    # plan and repayment; the intake and region proxies apply only below.

    # === Step 2: Add holders in the extended pre-2012 age bands ===
    # Income-contingent (Plan 1) loans began with the 1998 intake, aged 44 in
    # 2024. With ages fixed, later years' 1998-and-later intakes reach older
    # ages: in 2029, ages 45 to 49 (the 1998 to 2002 intakes).
    # Target: NONE people who are tertiary-educated, older than the base
    # year's oldest Plan 1 holder, from the 1998 to 2011 intakes, whose loan
    # is not written off: at 65 for the 2005 and earlier intakes, otherwise
    # about 29 years after the course started.
    max_plan1_age_base = base_year - _PLAN1_FIRST_UNI_START + 18
    plan1_written_off = np.where(
        uni_start_year <= _PLAN1_LAST_AGE_65_WRITEOFF_UNI_START,
        age >= _PLAN1_WRITEOFF_AGE,
        uni_start_year + _PLAN1_WRITEOFF_YEARS <= year,
    )
    plan1_new_cohort = (
        (new_plan == "NONE")
        & is_tertiary
        & (age > max_plan1_age_base)
        & (uni_start_year >= _PLAN1_FIRST_UNI_START)
        & (uni_start_year < _PLAN2_FIRST_UNI_START)
        & ~plan1_written_off
    )
    assign_new_borrowers(plan1_new_cohort)

    # === Step 3: Add holders in the extended 2012-2022 age bands ===
    # In the base year Plan 2 holders are at most the age of the 2012 intake
    # (30 in 2024). With ages fixed, by 2029 Plan 2 reaches age 35.
    # Target: NONE people who are tertiary-educated, older than the base
    # year's oldest Plan 2 holder, whose uni_start_year is 2012-2022.
    max_plan2_age_base = base_year - _PLAN2_FIRST_UNI_START + 18
    plan2_new_cohort = (
        (new_plan == "NONE")
        & is_tertiary
        & (age > max_plan2_age_base)
        & (uni_start_year >= _PLAN2_FIRST_UNI_START)
        & (uni_start_year < _PLAN5_FIRST_UNI_START)
    )
    assign_new_borrowers(plan2_new_cohort)

    # === Step 4: Add Plan 5 holders (new plan from 2023) ===
    # Plan 5 is England's, and did not exist in the base year. The other
    # nations' 2023-and-later intakes are on plans (2, 4 and 1) the base year
    # already holds at those ages, so no holders are added there.
    # Eligible: tertiary-educated NONE people in England who would have
    # started uni 2023+.
    # Age constraint: must be 21+ (finished 3-year degree) to be repaying.
    plan5_eligible = (
        (new_plan == "NONE")
        & is_tertiary
        & is_england
        & (uni_start_year >= _PLAN5_FIRST_UNI_START)
        & (age >= 21)
    )
    assign_new_borrowers(plan5_eligible)

    # Write back to the person table (without the merged region column).
    person_out = current_year.person.copy()
    person_out["student_loan_plan"] = new_plan
    person_out["student_loan_repayments"] = repayments
    current_year.person = person_out

    return current_year


def reset_uprating(
    dataset: UKMultiYearDataset,
):
    """Reset to the first year without carrying year-specific observations."""
    for year, current in dataset.datasets.items():
        for name, table in zip(current.table_names, current.tables):
            repeated = YEAR_SPECIFIC_INPUTS.intersection(
                table.columns[table.columns.duplicated()]
            )
            if repeated:
                raise ValueError(
                    f"The {name} table for {year} stores {sorted(repeated)} "
                    "more than once."
                )
    first_year = min(dataset.years)
    base = dataset[first_year]
    # Only years contributing observations need to match the base records.
    observed = {
        year: current
        for year, current in dataset.datasets.items()
        if year != first_year
        and any(YEAR_SPECIFIC_INPUTS.intersection(t.columns) for t in current.tables)
    }
    aligned = dataset
    if observed:
        # Keep this dataset's year keys: a year's time_period can be edited.
        view = copy.copy(dataset)
        view.datasets = {first_year: base, **observed}
        aligned = align_years(view)

    resets = {}
    for year, current in dataset.datasets.items():
        if year == first_year:
            continue
        reset = base.copy()
        reset.time_period = str(year)
        # Write to the backing tables. Enum properties can return decoded copies.
        for name, target, source in zip(
            reset.table_names, reset.tables, current.tables
        ):
            # Reset replaces the demographics. Never transplant a fitted split.
            target.drop(columns=list(SPLIT_INPUTS), errors="ignore", inplace=True)
            for column in YEAR_SPECIFIC_INPUTS:
                if column in source:
                    target[column] = getattr(aligned[year], name)[column]
                elif column in target:
                    del target[column]
        resets[year] = reset

    # Every year is ready, so a failure above leaves the dataset as it was.
    if resets:
        _release_years_from_url_cache(dataset)
    dataset.datasets.update(resets)
    return dataset


def reset_growthfactor_uprating(
    dataset: UKMultiYearDataset,
):
    # Later years copy the first year's amounts row by row, so every year's
    # rows must name the same records in the same order.
    align_years(dataset, in_place=True)
    uprating = _uprating_index_map()

    growthfactor_uprated_variables = {
        variable for variables in uprating.values() for variable in variables
    }
    growthfactor_uprated_variables.update(
        {"council_tax", "council_tax_benefit_reported", "rent", ISA_INTEREST}
    )
    growthfactor_uprated_variables.update(COUNTRY_UPRATED_INPUTS)
    growthfactor_uprated_variables.update(_unmapped_uprating_indices(uprating))
    growthfactor_uprated_variables.difference_update(DATASET_UPRATING_EXCLUSIONS)

    first_year = min(dataset.datasets.keys())
    base_year_dataset = dataset.datasets[first_year]
    base_energy = DECLARED_ENERGY_INPUTS.intersection(
        base_year_dataset.household.columns
    )

    for year in dataset.datasets:
        if year == first_year:
            continue
        current_year_dataset = dataset.datasets[year]
        current_energy = DECLARED_ENERGY_INPUTS.intersection(
            current_year_dataset.household.columns
        )
        shared_energy = current_energy.intersection(base_energy)
        replace_energy_group = bool(current_energy) and current_energy <= base_energy
        reset_energy = replace_energy_group or (
            current_year_dataset.energy_price_basis
            == base_year_dataset.energy_price_basis
        )
        preserve_bsp = BEREAVEMENT_SPLIT_INPUTS.issubset(
            base_year_dataset.person.columns
        ) or BEREAVEMENT_SPLIT_INPUTS.issubset(current_year_dataset.person.columns)

        # One declaration describes every stored energy amount. Keep the
        # later group intact if a partial reset would mix different bases.
        for table_name in current_year_dataset.table_names:
            base_table = getattr(base_year_dataset, table_name)
            current_table = getattr(current_year_dataset, table_name)
            for variable in growthfactor_uprated_variables:
                # Split BSP amounts do not reflect economic growth. In a
                # schema transition, the base amount can include other benefits.
                if variable == "bsp_reported" and preserve_bsp:
                    continue
                if variable in current_table.columns and variable in base_table.columns:
                    if (
                        variable == ISA_INTEREST
                        and current_year_dataset.isa_income_contract["projection"]
                        == "legacy_gross"
                    ):
                        continue
                    if variable == SAVINGS_INTEREST:
                        if (
                            current_year_dataset.isa_income_contract["projection"]
                            == "legacy_gross"
                        ):
                            values = gross_interest(base_year_dataset)
                            if (
                                current_year_dataset.isa_income_contract[
                                    "representation"
                                ]
                                == "additive"
                            ):
                                values = values - effective_tax_free(current_table)
                        else:
                            values = ordinary_interest(base_year_dataset)
                        current_table[variable] = values
                    else:
                        current_table[variable] = base_table[variable].values
        if reset_energy:
            for variable in shared_energy:
                current_year_dataset.household[variable] = base_year_dataset.household[
                    variable
                ].values
        if replace_energy_group:
            current_year_dataset.energy_price_basis = (
                base_year_dataset.energy_price_basis
            )

    return dataset
