"""Employment costs under the Employment Rights Act 1996 and related law.

The notice pay, accommodation offset and holiday share variables are memos:
no total lists them and supplying their inputs moves no firm total. Every new
input is hidden and defaults to 0. Northern Ireland reads its own limits.
"""

import numpy as np
import pytest

from policyengine_uk import CountryTaxBenefitSystem, Simulation

YEAR = 2026
ALWAYS = "2020-01-01.2035-12-31"

MEMOS = (
    "firm_statutory_notice_pay",
    "firm_accommodation_offset_adjustment",
    "firm_statutory_holiday_pay_share",
)
MEMO_INPUTS = {
    "firm_notice_leavers": 10,
    "firm_notice_average_service_years": 5,
    "firm_notice_weekly_pay": 600,
    "firm_accommodation_days_charged": 200,
    "firm_accommodation_daily_charge": 15,
    "firm_accommodation_days_free": 100,
}
FIRM_TOTALS = (
    "firm_statutory_cost",
    "firm_tax",
    "firm_only_tax",
    "firm_borne_tax",
    "firm_paybill_after_minimum_wage",
)
AGRICULTURAL_BLOCKS = (
    "scotland",
    "wales_grade_c",
    "wales_grade_d",
    "wales_grade_e",
    "ni_grade_2",
    "ni_grade_3",
    "ni_grade_4",
    "ni_grade_5",
)
NEW_INPUTS = (
    "firm_redundancy_service_years_under_22",
    "firm_redundancy_service_years_22_to_40",
    "firm_redundancy_service_years_41_and_over",
    "firm_redundancy_weekly_pay",
    "firm_notice_leavers",
    "firm_notice_average_service_years",
    "firm_notice_weekly_pay",
    "firm_guarantee_pay_days",
    "firm_guarantee_pay_daily_pay",
    "firm_medical_suspension_pay",
    "firm_maternity_suspension_pay",
    "firm_redundancy_time_off_employees",
    "firm_accommodation_days_charged",
    "firm_accommodation_daily_charge",
    "firm_accommodation_days_free",
    *(
        f"firm_agricultural_{block}_{kind}"
        for block in AGRICULTURAL_BLOCKS
        for kind in ("hours", "pay")
    ),
)
NEW_RESULTS = (
    "firm_statutory_redundancy_pay",
    "firm_guarantee_pay",
    "firm_suspension_pay",
    "firm_redundancy_time_off_pay",
    "firm_agricultural_wage_cost",
    *MEMOS,
)
COMPANY = {
    "firm_taxable_trading_profit": 1_000_000,
    "firm_paybill": 2_000_000,
    "firm_employees": 50,
    "firm_turnover": 3_000_000,
}


@pytest.fixture(scope="module")
def system():
    return CountryTaxBenefitSystem()


def calculate(variable, inputs, year=YEAR, reform=None):
    simulation = Simulation(
        situation={
            "firms": {
                "company": {name: {year: value} for name, value in inputs.items()}
            }
        },
        reform=reform,
    )
    return np.asarray(simulation.calculate(variable, year), dtype=float)[0]


def listed_terms(system, variable):
    """The variables a total adds or subtracts, resolving a parameter list."""
    terms = []
    for listing in (variable.adds, variable.subtracts):
        if isinstance(listing, str):
            node = system.parameters(f"{YEAR}-04-30")
            for step in listing.split("."):
                node = getattr(node, step)
            listing = node
        terms += list(listing or [])
    return set(terms)


# Memos


@pytest.mark.parametrize("memo", MEMOS)
def test_memo_is_a_term_of_no_total(system, memo):
    totals = [
        name
        for name, variable in system.variables.items()
        if memo in listed_terms(system, variable)
    ]
    assert totals == []


@pytest.mark.parametrize("total", FIRM_TOTALS)
def test_memo_inputs_move_no_firm_total(total):
    with_memos = {**COMPANY, **MEMO_INPUTS}
    assert calculate("firm_statutory_notice_pay", with_memos) == pytest.approx(
        10 * 5 * 600
    )
    # 100 x 11.10 - 200 x (15 - 11.10) = 330.
    assert calculate(
        "firm_accommodation_offset_adjustment", with_memos
    ) == pytest.approx(330, abs=0.01)
    assert calculate(total, with_memos) == pytest.approx(calculate(total, COMPANY))


# Inputs


@pytest.mark.parametrize("name", NEW_INPUTS)
def test_new_input_is_hidden_and_defaults_to_zero(system, name):
    variable = system.variables[name]
    assert variable.hidden_input
    assert not variable.formulas
    assert not variable.adds and not variable.subtracts
    assert variable.default_value == 0
    assert calculate(name, COMPANY) == 0


# The holiday share is a fixed share of the year, not a cost of the inputs.
@pytest.mark.parametrize(
    "name", [n for n in NEW_RESULTS if n != "firm_statutory_holiday_pay_share"]
)
def test_result_is_zero_with_default_inputs(name):
    assert calculate(name, COMPANY) == 0


# Northern Ireland reads its own limits


def test_guarantee_pay_northern_ireland_reads_its_own_limit():
    """GB and NI daily limits are equal in every year held, so reform the NI
    limit alone: only the NI firm moves."""
    reform = {
        "gov.economy_ni.employment_rights.guarantee_pay.daily_limit": {ALWAYS: 50}
    }
    inputs = {"firm_guarantee_pay_days": 20, "firm_guarantee_pay_daily_pay": 80}
    northern_ireland = {**inputs, "firm_region": "NORTHERN_IRELAND"}
    great_britain = {**inputs, "firm_region": "LONDON"}
    # 20 x 50 = 1,000 in NI; 20 x 41 = 820 in GB.
    assert calculate(
        "firm_guarantee_pay", northern_ireland, reform=reform
    ) == pytest.approx(1_000)
    assert calculate("firm_guarantee_pay", great_britain, reform=reform) == (
        pytest.approx(820)
    )


def test_redundancy_cap_does_not_reach_time_off_pay():
    """firm_redundancy_weekly_pay stays uncapped: the s.227 limit is applied
    inside firm_statutory_redundancy_pay only."""
    inputs = {
        "firm_redundancy_service_years_22_to_40": 1,
        "firm_redundancy_weekly_pay": 1_000,
        "firm_redundancy_time_off_employees": 1,
    }
    assert calculate("firm_redundancy_weekly_pay", inputs) == 1_000
    assert calculate("firm_statutory_redundancy_pay", inputs) == pytest.approx(751)
    assert calculate("firm_redundancy_time_off_pay", inputs) == pytest.approx(400)
