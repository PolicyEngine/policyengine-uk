"""DWP rate parameters against DWP's "Benefit and pension rates" publications.

The fixture fixtures/dwp_benefit_and_pension_rates.yaml lists, for each
parameter with a published counterpart, the rate for each fiscal year as
published by DWP (and HMRC for tax credits). Each year to 2025-26 appears in
two documents, that year's and the next year's, and the fixture holds the
value both agree on; for UC's 2021-22 amounts, which changed in October 2021,
it holds the April amounts. The 2026-27 rates are checked against SI 2026/148.
The 2027-28 entries cover DWP's proposed rates for Attendance Allowance, DLA
and PIP. Values are in the parameter's own unit and period.

Invariants:

1. Differential: the value PolicyEngine uses for each fiscal year (the
   parameter at 30 April, after uprating) equals the published rate.
2. No fixed-start uprating: no fixture parameter uprates from a fixed
   `start_instant`, which projects every year without a key from the start
   value and, after the last key, continues from the start value instead of
   the latest published rate.
3. Projections continue from the last published rate: for a series published
   through 2026-27, an uprated parameter in 2027-28 equals the 2026-27 rate
   times the change in its uprating index, so there is no jump when
   projections begin. The UC standard allowances are uprated by their own
   index, CPI times the change in the Universal Credit Act 2025 s.1 uplift,
   and are checked against it like any other series. The LCWRA element is
   checked against its own uprating index, which holds it for 2026-27 to
   2029-30 as s.3 freezes it. The full new and basic State Pension rates
   then round to the nearest 5p, as each Up-rating Order rounds them
   (``create_rate_projection``): 241.30 x 1.039 = 250.7107 gives 250.70, and
   184.90 x 1.039 = 192.1111 gives 192.10.
4. Housing Benefit non-dependant deductions: each year's bands and deductions
   are the published ones, and the scale, read with lower edges inclusive as
   reg 74(2) words them ("not less than"), never falls as income rises.
   (The HB and CTR formulas still call the scale with right=True and do not
   apply the reg 74(6)-(7) exemptions; that is a separate fix.)
"""

from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import numpy as np
import pytest
import yaml

from policyengine_uk.system import system

FIXTURE = yaml.safe_load(
    (
        Path(__file__).parent / "fixtures" / "dwp_benefit_and_pension_rates.yaml"
    ).read_text()
)
PARAMETERS = FIXTURE["parameters"]
# Rates projected to the nearest multiple of WEEKLY_RATE_ROUNDING.
WEEKLY_RATE_ROUNDING = "gov.dwp.state_pension.weekly_rate_rounding"
ROUNDED_WEEKLY_RATES = (
    "gov.dwp.state_pension.basic_state_pension.amount",
    "gov.dwp.state_pension.new_state_pension.amount",
)


def node(name: str):
    parameter = system.parameters
    for part in name.split("."):
        parameter = getattr(parameter, part)
    return parameter


CASES = [
    (name, int(year), value)
    for name, entry in PARAMETERS.items()
    for year, value in entry["values"].items()
]


@pytest.mark.parametrize(
    "name,year,published", CASES, ids=[f"{n}-{y}" for n, y, _ in CASES]
)
def test_parameter_equals_published_rate(name, year, published):
    """Invariant 1."""
    assert node(name)(f"{year}-04-30") == pytest.approx(published, abs=0.005)


DISABILITY_RATES = [
    name
    for name in PARAMETERS
    if name.startswith(
        ("gov.dwp.attendance_allowance.", "gov.dwp.dla.", "gov.dwp.pip.")
    )
]


@pytest.mark.parametrize("name", DISABILITY_RATES)
@pytest.mark.parametrize(
    "year,day_before,effective_date",
    [(2026, "2026-04-05", "2026-04-06"), (2027, "2027-04-11", "2027-04-12")],
)
def test_disability_rates_use_the_effective_date(
    name, year, day_before, effective_date
):
    """Check both sides of each commencement date before annualisation."""
    timeline = system.projected_timelines[name]
    before = next(point.value for point in timeline if point.instant_str <= day_before)
    after = next(
        point.value for point in timeline if point.instant_str <= effective_date
    )
    assert before == PARAMETERS[name]["values"][year - 1]
    assert after == PARAMETERS[name]["values"][year]


@pytest.mark.parametrize("name", sorted(PARAMETERS))
def test_no_start_instant_overrides_published_rates(name):
    """Invariant 2."""
    uprating = node(name).metadata.get("uprating")
    assert not (isinstance(uprating, dict) and "start_instant" in uprating)


@pytest.mark.parametrize("name", sorted(PARAMETERS))
def test_projection_continues_from_last_published_rate(name):
    """Invariant 3."""
    parameter = node(name)
    uprating = parameter.metadata.get("uprating")
    if not uprating:
        pytest.skip("not uprated")
    last = max(int(y) for y in PARAMETERS[name]["values"])
    if last < 2026:
        pytest.skip("series ends before 2026-27")
    index = node(uprating if isinstance(uprating, str) else uprating["parameter"])
    ratio = index(f"{last + 1}-01-01") / index(f"{last}-01-01")
    expected = PARAMETERS[name]["values"][last] * ratio
    if name in ROUNDED_WEEKLY_RATES:
        unit = Decimal(repr(node(WEEKLY_RATE_ROUNDING)(f"{last + 1}-04-30")))
        steps = (Decimal(repr(expected)) / unit).quantize(Decimal(1), ROUND_HALF_UP)
        expected = float(steps * unit)
    assert parameter(f"{last + 1}-04-30") == pytest.approx(expected, rel=1e-6)


NON_DEP = FIXTURE["housing_benefit_non_dependant_deductions"]
NON_DEP_SCALE = system.parameters.gov.dwp.housing_benefit.non_dep_deduction.amount


@pytest.mark.parametrize("year", sorted(NON_DEP))
def test_non_dependant_deductions_match_the_published_table(year):
    """Invariant 4: the published bands and deductions, read inclusively."""
    at = f"{year}-04-30"
    edges = NON_DEP[year]["lower_edges"]
    deductions = NON_DEP[year]["deductions"]
    brackets = NON_DEP_SCALE.brackets
    assert [b.threshold(at) for b in brackets] == pytest.approx([0] + edges)
    assert [b.amount(at) for b in brackets] == pytest.approx(deductions)
    scale = system.parameters(at).gov.dwp.housing_benefit.non_dep_deduction.amount
    incomes = np.array([0.0] + [e - 0.01 for e in edges] + edges)
    expected = [deductions[0]] + deductions[:-1] + deductions[1:]
    assert scale.calc(incomes) == pytest.approx(expected)
    grid = np.linspace(0, edges[-1] * 1.5, 2_001)
    values = scale.calc(grid)
    assert np.all(np.diff(values) >= 0) and values.min() == deductions[0]
