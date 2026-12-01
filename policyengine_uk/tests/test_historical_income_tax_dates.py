from pathlib import Path

import pytest
from policyengine_core.parameters import ParameterNode

from policyengine_uk import Simulation

ROOT = Path(__file__).resolve().parents[1] / "parameters/gov/hmrc/income_tax"


@pytest.fixture(scope="module")
def raw_income_tax():
    return ParameterNode("income_tax", directory_path=str(ROOT))


@pytest.mark.parametrize(
    "year,old,new",
    [
        (2015, None, 31_785),
        (2016, 31_785, 32_000),
        (2017, 32_000, 33_500),
        (2018, 33_500, 34_500),
        (2019, 34_500, 37_500),
        (2020, 37_500, 37_500),
    ],
)
def test_main_basic_rate_limit_at_the_tax_year_boundary(raw_income_tax, year, old, new):
    limit = raw_income_tax.rates.uk.brackets[1].threshold
    assert limit(f"{year}-04-05") == old
    assert limit(f"{year}-04-06") == new
    assert f"{year}-04-06" in {value.instant_str for value in limit.values_list}
    assert f"{year}-04-01" not in {value.instant_str for value in limit.values_list}


def test_personal_allowance_taper_starts_in_the_2010_tax_year(raw_income_tax):
    allowance = raw_income_tax.allowances.personal_allowance
    assert allowance.maximum_ANI("2010-04-05") is None
    assert allowance.reduction_rate("2010-04-05") is None
    assert allowance.maximum_ANI("2010-04-06") == 100_000
    assert allowance.reduction_rate("2010-04-06") == 0.5


def test_child_benefit_charge_limits_start_with_the_first_chargeable_week(
    raw_income_tax,
):
    charge = raw_income_tax.charges.CB_HITC
    assert charge.phase_out_start("2013-01-06") is None
    assert charge.phase_out_end("2013-01-06") is None
    assert charge.phase_out_start("2013-01-07") == 50_000
    assert charge.phase_out_end("2013-01-07") == 60_000


@pytest.mark.parametrize("year,expected", [(2009, 6_475), (2010, 6_474)])
def test_annual_personal_allowance_uses_the_taper_from_2010(year, expected):
    sim = Simulation(
        situation={
            "people": {
                "taxpayer": {
                    "age": {year: 40},
                    "adjusted_net_income": {year: 100_003},
                }
            }
        },
        reform={
            "gov.hmrc.income_tax.allowances.personal_allowance.amount": {
                f"{year}-01-01": 6_475
            }
        },
    )
    assert sim.calculate("personal_allowance", year).tolist() == [expected]
