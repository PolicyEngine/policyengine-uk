"""The statutory uprating inputs, their forecasts, and how scenarios move them.

The April uprating of the State Pension uses September CPI and May-July
earnings growth from the previous year. These tests check that forecasts of
those inputs follow the OBR where it publishes them, fall back to
calendar-year growth after, respond to macro scenarios applied before the
data load, and can be set directly. They also check that Pension Credit uses
the same May-July earnings input without inheriting the CPI and 2.5% elements
of the State Pension triple lock, and that the baseline follows Budget 2026's
adjusted triple lock from April 2030, which a parameter reform can undo.
"""

from decimal import ROUND_HALF_UP, Decimal

import numpy as np
import pandas as pd
import pytest

from policyengine_uk import Simulation
from policyengine_uk.data.dataset_schema import UKSingleYearDataset
from policyengine_uk.model_api import Scenario
from policyengine_uk.scenarios import no_economic_assumptions
from policyengine_uk.system import system

INPUTS = "gov.economic_assumptions.statutory_uprating_inputs"
OBR = "gov.economic_assumptions.yoy_growth.obr"
TRIPLE_LOCK = "gov.dwp.state_pension.triple_lock"
WEEKS_IN_YEAR = 52
# Undoes Budget 2026's adjustment: the full triple lock carries on after 2029.
FULL_TRIPLE_LOCK = {
    f"{TRIPLE_LOCK}.include_earnings": {"year:2030-01-01:100": True},
    f"{TRIPLE_LOCK}.earnings_path_guarantee": {"year:2030-01-01:100": False},
}

PENSIONER = {
    "people": {"person": {"age": {2026: 70}}},
    "benunits": {"benunit": {"members": ["person"]}},
    "households": {"household": {"members": ["person"]}},
}


def parameters_under(changes):
    simulation = Simulation(
        situation=PENSIONER,
        scenario=Scenario(parameter_changes=changes, applied_before_data_load=True),
    )
    return simulation.tax_benefit_system.parameters


def uprating(parameters, year):
    return parameters.gov.economic_assumptions.yoy_growth.triple_lock(f"{year}-01-01")


def earnings_uprating(parameters, year):
    return parameters.gov.economic_assumptions.yoy_growth.earnings_uprating(
        f"{year}-01-01"
    )


def nearest_5p(amount):
    """Nearest multiple of 5p, halves up, as each Order rounds the rates."""
    pennies = Decimal(repr(float(amount))).quantize(Decimal("0.000001")) * 20
    return float(pennies.quantize(Decimal(1), ROUND_HALF_UP) / 20)


def new_state_pension_weekly(parameters, year):
    return parameters.gov.dwp.state_pension.new_state_pension.amount(f"{year}-06-01")


def basic_state_pension_weekly(parameters, year):
    return parameters.gov.dwp.state_pension.basic_state_pension.amount(f"{year}-06-01")


def minimum_guarantee_weekly(parameters, relation_type, year):
    guarantee = parameters.gov.dwp.pension_credit.guarantee_credit.minimum_guarantee
    return getattr(guarantee, relation_type)(f"{year}-06-01")


def statutory_inputs(parameters):
    return parameters.gov.economic_assumptions.statutory_uprating_inputs


def test_april_2027_uses_published_may_july_2026_earnings():
    """ONS confirmed May-July 2026 total pay growth at 3.9% on 20 October,
    unchanged from September. April 2027's triple lock is max(3.5% CPI,
    3.9% earnings, 2.5%), so the new State Pension rises from £241.30 to
    £250.7107, £250.70 to the nearest 5p: 52 weeks of it is the £13,036.40
    of HM Treasury's Pension Tax Allowance explainer."""
    parameters = system.parameters
    inputs = statutory_inputs(parameters)
    assert inputs.cpi_september("2026-09-01") == pytest.approx(0.035)
    assert inputs.awe_total_pay_may_july("2026-07-01") == pytest.approx(0.039)
    assert parameters.gov.dwp.state_pension.triple_lock.minimum_rate(
        "2027-04-30"
    ) == pytest.approx(0.025)
    assert uprating(parameters, 2027) == pytest.approx(0.039)
    assert new_state_pension_weekly(parameters, 2027) == pytest.approx(250.70, abs=1e-9)


def test_pension_credit_uses_the_state_pension_statutory_earnings_input():
    parameters = system.parameters

    assert statutory_inputs(parameters).awe_total_pay_may_july(
        "2026-07-01"
    ) == pytest.approx(0.039)
    assert earnings_uprating(parameters, 2027) == pytest.approx(0.039)
    assert minimum_guarantee_weekly(parameters, "SINGLE", 2027) == pytest.approx(
        238 * 1.039, rel=1e-5
    )
    assert minimum_guarantee_weekly(parameters, "COUPLE", 2027) == pytest.approx(
        363.25 * 1.039, rel=1e-5
    )


def test_pension_credit_earnings_floor_rounds_and_never_reduces_the_guarantee():
    parameters = parameters_under(
        {
            f"{INPUTS}.awe_total_pay_may_july": {
                "2027": 0.0124,
                "2028": -0.004,
            }
        }
    )

    assert [
        earnings_uprating(parameters, year) for year in (2028, 2029)
    ] == pytest.approx([0.012, 0.0])
    for relation_type in ("SINGLE", "COUPLE"):
        guarantee_2027 = minimum_guarantee_weekly(parameters, relation_type, 2027)
        guarantee_2028 = minimum_guarantee_weekly(parameters, relation_type, 2028)
        guarantee_2029 = minimum_guarantee_weekly(parameters, relation_type, 2029)
        assert guarantee_2028 == pytest.approx(guarantee_2027 * 1.012, rel=1e-5)
        assert guarantee_2029 == pytest.approx(guarantee_2028, rel=1e-5)


def test_every_published_year_has_its_own_value():
    """A missing year would silently carry the previous year's figure."""
    inputs = statutory_inputs(system.parameters)
    for name, month_day, last_published in [
        ("cpi_september", "09-01", 2026),
        ("awe_total_pay_may_july", "07-01", 2026),
    ]:
        parameter = getattr(inputs, name)
        explicit = {value.instant_str for value in parameter.values_list}
        for year in range(2010, last_published + 1):
            assert f"{year}-{month_day}" in explicit, (name, year)


@pytest.mark.parametrize(
    "name, series, month_day, first_forecast_year",
    [
        ("cpi_september", "consumer_price_index", "09-01", 2027),
        ("awe_total_pay_may_july", "average_earnings", "07-01", 2027),
    ],
)
def test_forecasts_are_calendar_growth_plus_the_obr_gap(
    name, series, month_day, first_forecast_year
):
    parameters = system.parameters
    statutory = getattr(statutory_inputs(parameters), name)
    gap = getattr(statutory_inputs(parameters).forecast_gap, name)
    calendar = getattr(parameters.gov.economic_assumptions.yoy_growth.obr, series)
    last_year = max(int(v.instant_str[:4]) for v in calendar.values_list)
    assert last_year >= 2073
    for year in range(first_forecast_year, last_year + 1):
        observed = f"{year}-{month_day}"
        assert statutory(observed) == pytest.approx(
            calendar(f"{year}-01-01") + gap(observed), abs=1e-12
        ), year
        if year > 2031:
            # After the EFO horizon the forecast is calendar-year growth.
            assert gap(observed) == 0
    assert statutory(f"{last_year + 1}-{month_day}") is None


# OBR October 2026 EFO: September CPI from receipts Table 4.19 ("CPI used to
# uprate thresholds"), Q3 CPI from economy Table 1.7 for 2031, and Q2 average
# earnings growth on a year earlier from economy Table 1.6.
OBR_SEPTEMBER_CPI = {
    2027: 0.034400,
    2028: 0.020420,
    2029: 0.021727,
    2030: 0.020146,
    2031: 0.019997,
}
OBR_Q2_EARNINGS = {
    2027: 0.032961,
    2028: 0.021251,
    2029: 0.022559,
    2030: 0.024586,
    2031: 0.026141,
}


def test_baseline_forecasts_reproduce_the_obr_statutory_forecasts():
    """The gaps are measured from the calendar-year growth stored in
    yoy_growth.yaml, so stored growth plus the gap is the OBR's figure, to
    the 1e-5 the gaps are stored to. This fails if yoy_growth.yaml is
    refreshed without regenerating the gaps."""
    inputs = statutory_inputs(system.parameters)
    for year, value in OBR_SEPTEMBER_CPI.items():
        observed = inputs.cpi_september(f"{year}-09-01")
        assert observed == pytest.approx(value, abs=1e-5), year
    for year, value in OBR_Q2_EARNINGS.items():
        observed = inputs.awe_total_pay_may_july(f"{year}-07-01")
        assert observed == pytest.approx(value, abs=1e-5), year


def test_rule_reproduces_the_obr_triple_lock_forecast_from_its_own_inputs():
    """OBR October 2026 EFO, Table A.3, 'Triple-lock' guarantee: 3.9% in April
    2027 (May-July 2026 earnings, published before the forecast closed),
    3.4% in April 2028 (September 2027 CPI), 2.5% in April 2029-2031 and 2.6%
    in April 2032 (May-July 2031 earnings). The table's note 6 defines the row
    as the highest of earnings, CPI and 2.5%, the full triple lock, which gives
    the same rates."""
    parameters = parameters_under(FULL_TRIPLE_LOCK)
    assert [uprating(parameters, year) for year in range(2027, 2033)] == (
        pytest.approx([0.039, 0.034, 0.025, 0.025, 0.025, 0.026])
    )


def test_adjusted_triple_lock_on_the_october_2026_forecast():
    """Budget 2026, paragraph 5.23 and Box 5A: from April 2030 the rise is the
    highest of 2.5%, inflation and the amount needed to keep the pension's
    value relative to earnings as reached in April 2029.

    May-July earnings growth for 2029 to 2033 is 2.3%, 2.5%, 2.6%, 2.9% and
    3.1%, and September CPI is never above 2.2%. From the April 2029 level:

    - April 2030 and 2031: 2.5%. Earnings reach 1.023 x 1.025 = 1.048575 and
      the pension 1.025 x 1.025 = 1.050625.
    - April 2032: earnings reach 1.048575 x 1.026 = 1.075838, which needs a
      rise of 2.40%, so the 2.5% floor pays. The full triple lock pays 2.6%.
    - April 2033: earnings reach 1.075838 x 1.029 = 1.107037 and the pension is
      at 1.050625 x 1.025 = 1.076891, which needs 2.80%. The full triple lock
      pays 2.9%.
    - April 2034: the lead is used up, so both pay earnings growth, 3.1%.

    The full new State Pension is £279.15 a week in 2031-32 under both. Then
    £279.15 x 1.025 = £286.1288, £286.15 x 1.028 = £294.1622 and £294.15 x
    1.031 = £303.2687, against £279.15 x 1.026 = £286.4079, £286.40 x 1.029 =
    £294.7056 and £294.70 x 1.031 = £303.8357, each to the nearest 5p.

    The basic State Pension is £213.90 under both in 2031-32. Then £219.2475,
    £225.389 and £232.3874, against £219.4614, £225.8141 and £232.7998.
    """
    adjusted = system.parameters
    full = parameters_under(FULL_TRIPLE_LOCK)
    years = range(2030, 2035)

    assert [uprating(adjusted, year) for year in years] == pytest.approx(
        [0.025, 0.025, 0.025, 0.028, 0.031]
    )
    assert [uprating(full, year) for year in years] == pytest.approx(
        [0.025, 0.025, 0.026, 0.029, 0.031]
    )
    assert [new_state_pension_weekly(adjusted, year) for year in years] == (
        pytest.approx([272.35, 279.15, 286.15, 294.15, 303.25], abs=1e-9)
    )
    assert [new_state_pension_weekly(full, year) for year in years] == (
        pytest.approx([272.35, 279.15, 286.40, 294.70, 303.85], abs=1e-9)
    )
    assert [basic_state_pension_weekly(adjusted, year) for year in years] == (
        pytest.approx([208.70, 213.90, 219.25, 225.40, 232.40], abs=1e-9)
    )
    assert [basic_state_pension_weekly(full, year) for year in years] == (
        pytest.approx([208.70, 213.90, 219.45, 225.80, 232.80], abs=1e-9)
    )
    # Pension Credit's guarantee keeps its own link to each year's earnings.
    for year in years:
        for relation_type in ("SINGLE", "COUPLE"):
            assert minimum_guarantee_weekly(
                adjusted, relation_type, year
            ) == minimum_guarantee_weekly(full, relation_type, year)


def pensioner_in_2032(changes=None, **amounts):
    """A single homeowner of 70 in 2032-33, with these annual amounts."""
    return Simulation(
        situation={
            "people": {
                "person": {
                    "age": {2032: 70},
                    **{name: {2032: amount} for name, amount in amounts.items()},
                }
            },
            "benunits": {"benunit": {"members": ["person"]}},
            "households": {
                "household": {
                    "members": ["person"],
                    "region": {2032: "NORTH_EAST"},
                    "tenure_type": {2032: "OWNED_OUTRIGHT"},
                }
            },
        },
        scenario=changes
        and Scenario(parameter_changes=changes, applied_before_data_load=True),
    )


def amount_in_2032(simulation, name):
    return float(simulation.calculate(name, 2032).sum())


@pytest.mark.parametrize(
    "private_pension, tax_change, pension_credit_change, net_change",
    [(5_000, 2.60, 0, 10.40), (0, 2.60, -10.40, 0)],
    ids=["private pension", "no other income"],
)
def test_what_the_adjustment_takes_from_a_pensioner_in_2032(
    private_pension, tax_change, pension_credit_change, net_change
):
    """The full new State Pension is 52 x £286.15 = £14,879.80 for 2032-33, and
    52 x £286.40 = £14,892.80 under the full triple lock, £13.00 more. Income
    Tax takes 20% of that, £2.60, which leaves £10.40. With £5,000 of private
    pension there is no Pension Credit, so all of it is lost. With no other
    income, Guarantee Credit tops up income after tax to the same £280.59 a week
    under both, so nothing is."""
    amounts = {
        "state_pension_reported": 286.15 * WEEKS_IN_YEAR,
        "private_pension_income": private_pension,
    }
    adjusted = pensioner_in_2032(**amounts)
    full = pensioner_in_2032(FULL_TRIPLE_LOCK, **amounts)

    def lost(name):
        return amount_in_2032(full, name) - amount_in_2032(adjusted, name)

    assert amount_in_2032(adjusted, "state_pension") == pytest.approx(
        14_879.80, abs=0.01
    )
    assert lost("state_pension") == pytest.approx(13.00, abs=0.01)
    assert lost("income_tax") == pytest.approx(tax_change, abs=0.01)
    assert lost("pension_credit") == pytest.approx(pension_credit_change, abs=0.01)
    assert lost("household_net_income") == pytest.approx(net_change, abs=0.01)


def test_a_pension_reported_for_2032_is_split_at_the_baseline_full_rate():
    """£14,892.80 is the full new State Pension under the full triple lock, but
    £13.00 more than the baseline's £14,879.80. The model reads the £13.00 as
    additional pension, under the baseline and under the reform."""
    for changes, new in ((None, 14_879.80), (FULL_TRIPLE_LOCK, 14_892.80)):
        simulation = pensioner_in_2032(changes, state_pension_reported=14_892.80)
        assert amount_in_2032(simulation, "new_state_pension") == pytest.approx(
            new, abs=0.01
        )
        assert amount_in_2032(simulation, "additional_state_pension") == (
            pytest.approx(13.00, abs=0.01)
        )


@pytest.mark.parametrize("route", ["scenario", "reform dictionary"])
@pytest.mark.parametrize(
    "earnings, inflation, minimum, rises, weekly",
    [
        # £265.70 x 1.11 = £294.927, x 1.025 = £302.3238 and x 1.10 = £332.53.
        (True, True, 0.025, [0.11, 0.025, 0.10], [294.95, 302.30, 332.55]),
        (True, True, 0, [0.11, 0, 0.10], [294.95, 294.95, 324.45]),
        (False, True, 0, [0.11, 0, 0.01], [294.95, 294.95, 297.90]),
        (False, False, 0, [0, 0, 0], [265.70, 265.70, 265.70]),
    ],
    ids=["full triple lock", "double lock", "CPI link", "freeze"],
)
def test_reforms_that_replace_the_adjusted_triple_lock(
    route, earnings, inflation, minimum, rises, weekly
):
    """Each reform in the table in state-pension.md gives its own rule from
    April 2030, whatever the forecasts: here earnings inputs of 8%, -4% and 10%
    and CPI of 11%, -2% and 1% for April 2030 to April 2032."""
    period = "year:2030-01-01:100"
    changes = {
        f"{INPUTS}.awe_total_pay_may_july": {"2029": 0.08, "2030": -0.04, "2031": 0.1},
        f"{INPUTS}.cpi_september": {"2029": 0.11, "2030": -0.02, "2031": 0.01},
        f"{TRIPLE_LOCK}.include_earnings": {period: earnings},
        f"{TRIPLE_LOCK}.include_inflation": {period: inflation},
        f"{TRIPLE_LOCK}.minimum_rate": {period: minimum},
        f"{TRIPLE_LOCK}.earnings_path_guarantee": {period: False},
    }
    if route == "scenario":
        parameters = parameters_under(changes)
    else:
        simulation = Simulation(situation=PENSIONER, reform=changes)
        parameters = simulation.tax_benefit_system.parameters
    years = range(2030, 2033)
    assert [uprating(parameters, year) for year in years] == pytest.approx(rises)
    assert [new_state_pension_weekly(parameters, year) for year in years] == (
        pytest.approx(weekly, abs=1e-9)
    )


def test_horizon_runs_to_the_end_of_the_economic_assumptions():
    triple_lock = system.parameters.gov.economic_assumptions.yoy_growth.triple_lock
    years = sorted(int(value.instant_str[:4]) for value in triple_lock.values_list)
    assert years[0] == 2011
    assert years[-1] == 2074
    assert years == list(range(2011, 2075))
    # 2035 onwards follows the long-run earnings path, not a value carried
    # from the last year of the old horizon (2034).
    assert uprating(system.parameters, 2040) == pytest.approx(0.038)


def test_macro_scenario_on_calendar_growth_moves_the_uprating():
    """Raising 2027 earnings growth from 2.99% to 5% moves May-July 2027
    earnings with it (plus the OBR gap, 0.306pp) and so the April 2028 rise.

    Calendar-year series are keyed to 1 January, so the change is keyed
    year:2027-01-01:1; a bare "2027" names the fiscal year from 6 April 2027
    and would change the 2028 calendar-year value instead."""
    parameters = parameters_under(
        {f"{OBR}.average_earnings": {"year:2027-01-01:1": 0.05}}
    )
    assert statutory_inputs(parameters).awe_total_pay_may_july(
        "2027-07-01"
    ) == pytest.approx(0.05 + 0.00306)
    assert uprating(parameters, 2028) == pytest.approx(0.053)
    assert uprating(system.parameters, 2028) == pytest.approx(0.034)
    assert new_state_pension_weekly(parameters, 2028) > new_state_pension_weekly(
        system.parameters, 2028
    )
    # Only that year moves.
    assert uprating(parameters, 2029) == uprating(system.parameters, 2029)


def test_macro_scenario_moves_the_state_pension_in_a_microsimulation():
    """The rate reaches the benefit: a full-rate new State Pension recipient
    in 2026 data is paid the uprated full rate in 2028."""
    person = pd.DataFrame(
        {
            "person_id": [1],
            "person_benunit_id": [1],
            "person_household_id": [1],
            "age": [70],
            "state_pension_reported": [241.30 * WEEKS_IN_YEAR],
        }
    )
    dataset = UKSingleYearDataset(
        person=person,
        benunit=pd.DataFrame({"benunit_id": [1]}),
        household=pd.DataFrame(
            {
                "household_id": [1],
                "region": ["LONDON"],
                "tenure_type": ["OWNED_OUTRIGHT"],
                "council_tax": [2_000.0],
                "rent": [0.0],
            }
        ),
        fiscal_year=2026,
    )
    scenario = Scenario(
        parameter_changes={f"{OBR}.average_earnings": {"year:2027-01-01:1": 0.05}},
        applied_before_data_load=True,
    )
    baseline = Simulation(dataset=dataset)
    reformed = Simulation(dataset=dataset, scenario=scenario)

    baseline_pension = float(baseline.calculate("new_state_pension", 2028)[0])
    reformed_pension = float(reformed.calculate("new_state_pension", 2028)[0])
    # Each April's rate is the year before's, uprated, to the nearest 5p:
    # £241.30 x 1.039 = £250.7107 gives £250.70 for April 2027, then
    # £250.70 x 1.034 = £259.2238 gives £259.20 and £250.70 x 1.053 =
    # £263.9871 gives £264.00 for April 2028. Simulations hold float32, so
    # compare to half a penny.
    assert baseline_pension == pytest.approx(259.20 * WEEKS_IN_YEAR, abs=0.005)
    assert reformed_pension == pytest.approx(264.00 * WEEKS_IN_YEAR, abs=0.005)


def test_setting_a_statutory_input_directly_overrides_its_forecast():
    """A scenario can supply September CPI and May-July earnings itself, for
    example from a model of the monthly series. The value replaces the
    forecast for that year only, whatever calendar-year growth says."""
    parameters = parameters_under(
        {
            f"{INPUTS}.awe_total_pay_may_july": {"2027": 0.07},
            f"{INPUTS}.cpi_september": {"2028": 0.061},
            f"{OBR}.average_earnings": {"year:2027-01-01:1": 0.01},
        }
    )
    assert uprating(parameters, 2028) == pytest.approx(0.07)
    assert uprating(parameters, 2029) == pytest.approx(0.061)
    assert uprating(parameters, 2030) == uprating(system.parameters, 2030)
    inputs = statutory_inputs(parameters)
    assert inputs.awe_total_pay_may_july("2028-07-01") == pytest.approx(
        statutory_inputs(system.parameters).awe_total_pay_may_july("2028-07-01")
    )


def test_adjusted_triple_lock_lets_earnings_catch_up():
    """From April 2030: rises of at least max(CPI, 2.5%), and the pension
    never below an earnings link from its April 2029 level.

    Earnings inputs of 1.0% (May-July 2029 and 2030) then 6.0% (2031) and
    3.0% (2032), CPI 2.0% throughout:

    - April 2030 and 2031: the floor, 2.5%, is above earnings (the full
      triple lock would also pay 2.5%).
    - April 2032: the earnings path has grown 1.01 x 1.01 x 1.06 = 1.0813
      from the 2029-30 level against 1.025 x 1.025 = 1.0506 for the pension,
      so it rises by 1.0813 / 1.0506 - 1 = 2.92%, rounded up to 3.0%, where
      the full triple lock pays 6.0%.
    - April 2033: the path grows 3.0% to 1.1137 and the pension, at
      1.0821, again needs 2.92%, rounded up to 3.0%, as the full triple lock
      pays.

    The guarantee holds for the uprating percentages. Each year's weekly rate
    is then the year before's raised by that percentage to the nearest 5p, as
    in any year, so the rate can sit a few pence below the earnings path:
    s.150A(4) lets the rounding go below the minimum, as in April 2019, when
    earnings growth of 2.6% took £164.35 to £168.6231 and the Order set
    £168.60.
    """
    growth = {
        f"{INPUTS}.awe_total_pay_may_july": {
            "2029": 0.01,
            "2030": 0.01,
            "2031": 0.06,
            "2032": 0.03,
        },
        f"{INPUTS}.cpi_september": {str(year): 0.02 for year in range(2029, 2033)},
    }
    adjusted = parameters_under(growth)
    full = parameters_under({**growth, **FULL_TRIPLE_LOCK})

    assert [uprating(full, year) for year in range(2030, 2034)] == (
        pytest.approx([0.025, 0.025, 0.06, 0.03])
    )
    assert [uprating(adjusted, year) for year in range(2030, 2034)] == (
        pytest.approx([0.025, 0.025, 0.030, 0.030])
    )
    # Unchanged before the switch.
    for year in range(2027, 2030):
        assert uprating(adjusted, year) == uprating(full, year)

    previous = new_state_pension_weekly(adjusted, 2029)
    assert previous == new_state_pension_weekly(full, 2029)
    level = earnings_path = 1.0
    for year in range(2030, 2034):
        rise = uprating(adjusted, year)
        level *= 1 + rise
        earnings_path *= 1 + [0.01, 0.01, 0.06, 0.03][year - 2030]
        assert level >= earnings_path * (1 - 1e-12)
        rate = new_state_pension_weekly(adjusted, year)
        assert rate == pytest.approx(nearest_5p(previous * (1 + rise)), abs=1e-9)
        assert rate <= new_state_pension_weekly(full, year)
        previous = rate


def test_adjusted_triple_lock_starts_in_april_2030():
    triple_lock = system.parameters.gov.dwp.state_pension.triple_lock
    for year in range(2011, 2075):
        adjusted = year >= 2030
        april = f"{year}-04-30"
        assert triple_lock.earnings_path_guarantee(april) == adjusted, year
        # The earnings element was also suspended for April 2022.
        assert triple_lock.include_earnings(april) != (adjusted or year == 2022), year


def test_without_the_triple_lock_the_pension_follows_earnings():
    """With the triple lock off, the statutory review (SSAA 1992 s150A)
    requires a rise of at least earnings growth, and none when earnings
    fall: 1.2% and then 0%, where the triple lock pays its 2.5% floor. From
    April 2030 it is still each year's earnings growth: 2.3%, 2.5% and 2.6%
    on the OBR's forecast for May-July 2029 to 2031."""
    growth = {
        f"{INPUTS}.awe_total_pay_may_july": {"2027": 0.012, "2028": -0.004},
        f"{INPUTS}.cpi_september": {"2027": 0.02, "2028": 0.02},
    }
    triple_lock = parameters_under(growth)
    no_triple_lock = parameters_under(
        {**growth, f"{TRIPLE_LOCK}.active": {"year:2028-01-01:100": False}}
    )
    assert [uprating(triple_lock, year) for year in (2028, 2029)] == (
        pytest.approx([0.025, 0.025])
    )
    assert [uprating(no_triple_lock, year) for year in (2028, 2029)] == (
        pytest.approx([0.012, 0.0])
    )
    assert [uprating(no_triple_lock, year) for year in (2030, 2031, 2032)] == (
        pytest.approx([0.023, 0.025, 0.026])
    )
    assert uprating(no_triple_lock, 2027) == uprating(triple_lock, 2027)


@pytest.mark.parametrize("route", ["scenario", "reform dictionary"])
def test_a_freeze_and_then_an_earnings_link_is_not_made_up(route):
    """With the triple lock off from April 2030 and no rise that year, the
    pension follows earnings from there: £265.70, then x 1.025 = £272.3425 and
    £272.35 x 1.026 = £279.4311, to the nearest 5p. The baseline's earnings
    path guarantee is part of the triple lock, so it doesn't make up the
    freeze."""
    changes = {
        f"{TRIPLE_LOCK}.active": {"year:2030-01-01:100": False},
        f"{TRIPLE_LOCK}.outturn": {"2030": 0},
    }
    if route == "scenario":
        parameters = parameters_under(changes)
    else:
        simulation = Simulation(situation=PENSIONER, reform=changes)
        parameters = simulation.tax_benefit_system.parameters
    years = range(2030, 2033)
    assert [uprating(parameters, year) for year in years] == (
        pytest.approx([0, 0.025, 0.026])
    )
    assert [new_state_pension_weekly(parameters, year) for year in years] == (
        pytest.approx([265.70, 272.35, 279.45], abs=1e-9)
    )


def test_no_economic_assumptions_leaves_only_the_floor():
    simulation = Simulation(situation=PENSIONER, scenario=no_economic_assumptions)
    parameters = simulation.tax_benefit_system.parameters
    cutoff_year = int(simulation.default_input_period)
    for year in range(cutoff_year + 2, 2075):
        assert uprating(parameters, year) == pytest.approx(0.025), year


def test_numpy_inputs_are_accepted():
    """Draws from a time-series model often arrive as numpy scalars."""
    simulation = Simulation(situation=PENSIONER)
    simulation.apply_parameter_changes(
        {
            f"{INPUTS}.cpi_september": {"2027": np.float64(0.045)},
            f"{OBR}.average_earnings": {"year:2028-01-01:1": np.float64(0.031)},
        }
    )
    parameters = simulation.tax_benefit_system.parameters
    assert uprating(parameters, 2028) == pytest.approx(0.045)
    assert uprating(parameters, 2029) == pytest.approx(0.031)


def test_a_zero_input_is_kept_not_forecast():
    """Zero is a value, not a missing figure: with the triple lock off, the
    rise is the 0% earnings input, not the 2.4% forecast."""
    parameters = parameters_under(
        {
            f"{INPUTS}.awe_total_pay_may_july": {"2027": 0.0},
            f"{INPUTS}.cpi_september": {"2027": 0.0},
            f"{TRIPLE_LOCK}.active": {"year:2028-01-01:1": False},
        }
    )
    inputs = statutory_inputs(parameters)
    assert inputs.awe_total_pay_may_july("2027-07-01") == 0
    assert inputs.cpi_september("2027-09-01") == 0
    assert uprating(parameters, 2028) == 0


def test_no_economic_assumptions_zeroes_the_forecast_inputs():
    simulation = Simulation(situation=PENSIONER, scenario=no_economic_assumptions)
    inputs = statutory_inputs(simulation.tax_benefit_system.parameters)
    cutoff_year = int(simulation.default_input_period)
    for year in range(max(cutoff_year, 2027), 2074):
        assert inputs.cpi_september(f"{year}-09-01") == 0, year
        assert inputs.awe_total_pay_may_july(f"{year}-07-01") == 0, year
        assert inputs.forecast_gap.cpi_september(f"{year}-09-01") == 0, year


def test_policy_levers_apply_from_the_april_of_the_year_they_name():
    """A floor of 3% keyed to the bare year 2028 (the fiscal year from
    6 April 2028) sets the April 2028 rise, read on 30 April, and no other
    year's; so do the include flags."""
    low_growth = {
        f"{INPUTS}.awe_total_pay_may_july": {"2027": 0.01, "2028": 0.01},
        f"{INPUTS}.cpi_september": {"2027": 0.05, "2028": 0.01},
    }
    floor = parameters_under(
        {**low_growth, f"{TRIPLE_LOCK}.minimum_rate": {"2028": 0.03}}
    )
    assert [uprating(floor, year) for year in (2028, 2029)] == pytest.approx(
        [0.05, 0.025]
    )
    floor_binds = parameters_under(
        {
            **low_growth,
            f"{INPUTS}.cpi_september": {"2027": 0.01, "2028": 0.01},
            f"{TRIPLE_LOCK}.minimum_rate": {"2028": 0.03},
        }
    )
    assert [uprating(floor_binds, year) for year in (2027, 2028, 2029)] == (
        pytest.approx([0.039, 0.03, 0.025])
    )
    no_cpi = parameters_under(
        {**low_growth, f"{TRIPLE_LOCK}.include_inflation": {"2028": False}}
    )
    assert uprating(no_cpi, 2028) == pytest.approx(0.025)


def test_inputs_are_rounded_to_published_precision():
    """The review uses the published one-decimal figure: 3.04% CPI pays
    3.0%."""
    parameters = parameters_under(
        {
            f"{INPUTS}.cpi_september": {"2027": 0.0304},
            f"{INPUTS}.awe_total_pay_may_july": {"2027": 0.0296},
        }
    )
    assert uprating(parameters, 2028) == pytest.approx(0.030)


def test_horizon_ends_with_the_shorter_calendar_series():
    parameters = parameters_under(
        {f"{OBR}.consumer_price_index": {"year:2075-01-01:1": 0.02}}
    )
    triple_lock = parameters.gov.economic_assumptions.yoy_growth.triple_lock
    assert max(int(v.instant_str[:4]) for v in triple_lock.values_list) == 2074


def test_the_rule_needs_the_forecasts_filled_in_first():
    """Read before the forecasts are filled in, September 2027 CPI is still
    null, and the rule refuses rather than guessing."""
    from policyengine_uk.parameters.gov.dwp.state_pension.triple_lock.create_triple_lock import (
        read_uprating_years,
    )
    from policyengine_uk.tax_benefit_system import CountryTaxBenefitSystem

    raw = CountryTaxBenefitSystem()
    raw.reset_parameters()
    with pytest.raises(ValueError, match="September 2027 CPI"):
        read_uprating_years(raw.parameters)
