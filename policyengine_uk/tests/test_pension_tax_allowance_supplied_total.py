"""A supplied total displaces the pensioner increase, as for CPS transfers."""

import pytest

from policyengine_uk import Simulation
from policyengine_uk.tests.test_cps_marriage_tax_reforms import CPS, EXPANDED, couple
from policyengine_uk.tests.test_pensioner_personal_allowance import PENSIONER

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")


def simulation(year, first, second, *, transfer=True, raised=True):
    pensioner = dict(age=70, private_pension_income=13_036.40, state_pension=0)
    # Hold pay at £12,500 even after the modelled 2029 salary sacrifice response.
    spouse = dict(
        age=55, employment_income=12_500, salary_sacrifice_broad_base_haircut=0
    )
    if first is not None:
        pensioner["allowances"] = first
    if second is not None:
        spouse["allowances"] = second
    reform = {PENSIONER: {str(year): 20_000}} if raised else {}
    if transfer:
        reform.update({f"{CPS}.{k}": {str(year): v} for k, v in EXPANDED.items()})
    return Simulation(
        situation=couple(year, pensioner, spouse, married=transfer), reform=reform
    )


@pytest.mark.parametrize("year", [2027, 2028, 2029])
@pytest.mark.parametrize("raised", [False, True])
def test_supplied_total_with_full_transfer(year, raised):
    sim = simulation(year, 12_570, 12_570, raised=raised)
    # £12,570 - £12,500 transfers. Step 6 covers 20% of £396.40.
    assert sim.calculate("cps_personal_allowance_transfer", year)[0] == pytest.approx(
        70, abs=0.01
    )
    assert sim.calculate("pension_tax_allowance", year)[0] == pytest.approx(
        79.28, abs=0.01
    )
    assert sim.calculate("income_tax", year)[0] == pytest.approx(0, abs=0.01)


@pytest.mark.parametrize(
    "first, second, reduction, tax",
    [
        # An omitted spouse's total is zero. The full reduction is still
        # ceil(20% of £466.40) = £94, capped at the pensioner's tax.
        (12_570, None, 93.28, 0),
        (None, 12_570, 94, 2_607.28 - 94),
        (12_000, 12_570, 94, 207.28 - 94),
        (21_000, 12_570, 0, 0),
        # Without an override the £20,000 allowance covers the pension.
        (None, None, 0, 0),
    ],
)
def test_without_transfer(first, second, reduction, tax):
    sim = simulation(2027, first, second, transfer=False)
    assert sim.calculate("income_tax", 2027)[0] == pytest.approx(tax, abs=0.01)
    assert sim.calculate("pension_tax_allowance", 2027)[0] == pytest.approx(
        reduction, abs=0.01
    )
