"""A supplied total of allowances sets how much of the pensioner increase counts."""

import pytest

from policyengine_uk import Simulation
from policyengine_uk.tests.test_cps_marriage_tax_reforms import CPS, EXPANDED, couple
from policyengine_uk.tests.test_pensioner_personal_allowance import PENSIONER
from policyengine_uk.variables.gov.hmrc.income_tax.allowances.allowances import (
    allowances,
)
from policyengine_uk.variables.gov.hmrc.income_tax.reliefs.pension_tax_allowance import (
    OTHER_RELIEFS_IN_ALLOWANCES,
)

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")


def simulation(
    year, first, second, *, transfer=True, raised=True, amount=20_000, pension=13_036.40
):
    pensioner = dict(age=70, private_pension_income=pension, state_pension=0)
    # Hold pay at £12,500 even after the modelled 2029 salary sacrifice response.
    spouse = dict(
        age=55, employment_income=12_500, salary_sacrifice_broad_base_haircut=0
    )
    if first is not None:
        pensioner["allowances"] = first
    if second is not None:
        spouse["allowances"] = second
    reform = {PENSIONER: {str(year): amount}} if raised else {}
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
        # Totals below the ordinary allowance don't show whether they hold the
        # increase, so the £20,000 stands.
        (None, 12_570, 0, 2_607.28),
        (12_000, 12_570, 0, 207.28),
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


@pytest.mark.parametrize(
    "amount, tax",
    # The same person without a supplied total pays this, too: see
    # test_pension_tax_allowance_uses_untapered_amount. £13,186.40 is £150 over
    # the new State Pension, so £50 comes off a maximum of £8 or £48.
    [(13_000, 37.28), (12_800, 77.28)],
)
def test_a_total_that_holds_the_increase_changes_nothing(amount, tax):
    sim = simulation(
        2027, amount, 12_570, transfer=False, amount=amount, pension=13_186.40
    )
    assert sim.calculate("income_tax", 2027)[0] == pytest.approx(tax, abs=0.01)
    assert sim.calculate("pension_tax_allowance", 2027)[0] == 0


def test_other_reliefs_in_the_total_do_not_raise_the_allowance():
    # A total of £13,020 with a setting of £12,800: the maximum is
    # ceil(20% of £236.40) = £48, and the tax £16.40 x 20% = £3.28.
    sim = simulation(2027, 13_020, 12_570, transfer=False, amount=12_800)
    assert sim.calculate("pension_tax_allowance", 2027)[0] == pytest.approx(
        3.28, abs=0.01
    )


def test_every_other_part_of_the_total_is_known():
    assert set(allowances.adds) == {"personal_allowance", *OTHER_RELIEFS_IN_ALLOWANCES}


@pytest.mark.parametrize(
    "amount, pension, total, gift, receipt, reduction, tax",
    [
        # £13,000 - £1,300 given + £870 = £12,570. The maximum follows the
        # £13,000: ceil(20% of £36.40) = £8 of the £93.28.
        (13_000, 13_036.40, 12_570, 870, {"marriage_allowance": 1_300}, 8, 85.28),
        # £12,570 and a £200 gift: £94 less £150 / 3. Tax £416.40 x 20%.
        (20_000, 13_186.40, 12_770, 200, {}, 44, 39.28),
        (20_000, 13_186.40, 12_770.37, 200.37, {}, 44, 39.21),
        (20_000, 13_186.40, 12_769.99, 200, {}, 0, 83.28),
    ],
)
def test_reliefs_entered_by_name_come_out_of_the_total(
    amount, pension, total, gift, receipt, reduction, tax
):
    pensioner = dict(
        age=70,
        private_pension_income=pension,
        state_pension=0,
        allowances=total,
        charitable_investment_gifts=gift,
    )
    spouse = dict(age=55, employment_income=30_000, allowances=12_570, **receipt)
    sim = Simulation(
        situation=couple(2027, pensioner, spouse, married=bool(receipt)),
        reform={PENSIONER: {"2027": amount}},
    )
    assert sim.calculate("pension_tax_allowance", 2027)[0] == pytest.approx(
        reduction, abs=0.01
    )
    assert sim.calculate("income_tax", 2027)[0] == pytest.approx(tax, abs=0.01)


@pytest.mark.parametrize("supplied", [False, True])
def test_an_amount_given_to_a_spouse_is_added_back(supplied):
    # She holds £13,500 and gives 10%: £12,150 left, tax (£13,000 - £12,150) x
    # 20% = £170. The maximum follows the £13,500, so there is no reduction. The
    # supplied totals are the amounts that the model works out itself.
    pensioner = dict(
        age=70,
        private_pension_income=13_000,
        state_pension=0,
        makes_marriage_allowance_election=True,
    )
    spouse = dict(age=55, employment_income=30_000)
    if supplied:
        pensioner["allowances"] = 12_150
        spouse["allowances"] = 12_570
    sim = Simulation(
        situation=couple(2027, pensioner, spouse), reform={PENSIONER: {"2027": 13_500}}
    )
    assert sim.calculate("pension_tax_allowance", 2027)[0] == 0
    assert sim.calculate("income_tax", 2027)[0] == pytest.approx(170, abs=0.01)


@pytest.mark.parametrize("receipt", [{}, {"marriage_allowance": 1_350}])
def test_a_gift_that_only_the_totals_or_the_spouse_show(receipt):
    # The same £12,150 without her election: tax (£13,036.40 - £12,150) x 20%.
    pensioner = dict(
        age=70, private_pension_income=13_036.40, state_pension=0, allowances=12_150
    )
    spouse = dict(age=60, employment_income=30_000, allowances=12_570, **receipt)
    sim = Simulation(
        situation=couple(2027, pensioner, spouse), reform={PENSIONER: {"2027": 13_500}}
    )
    assert sim.calculate("pension_tax_allowance", 2027)[0] == 0
    assert sim.calculate("income_tax", 2027)[0] == pytest.approx(177.28, abs=0.01)


@pytest.mark.parametrize("held, reduction", [(12_569.99, 0), (12_570, 93.28)])
def test_the_ordinary_allowance_is_the_limit(held, reduction):
    sim = simulation(2027, held, 12_570, transfer=False)
    assert sim.calculate("pension_tax_allowance", 2027)[0] == pytest.approx(
        reduction, abs=0.01
    )


@pytest.mark.parametrize("region, rate", [("LONDON", 0.20), ("SCOTLAND", 0.19)])
def test_a_gift_that_a_full_transfer_gives_back(region, rate):
    # Entered totals of a run in which she gave £1,300 of £13,000. The tax puts
    # it back for this couple, so £186.40 is taxed and no reduction is left.
    year = 2027
    situation = couple(
        year,
        dict(
            age=70,
            private_pension_income=13_186.40,
            state_pension=0,
            allowances=11_700,
            makes_marriage_allowance_election=True,
            cps_baseline_marriage_allowance_debit=1_300,
        ),
        dict(
            age=55,
            employment_income=30_000,
            allowances=12_570,
            cps_baseline_marriage_allowance_debit=0,
        ),
        region=region,
    )
    reform = {f"{CPS}.{k}": {str(year): v} for k, v in EXPANDED.items()}
    sim = Simulation(
        situation=situation, reform={**reform, PENSIONER: {str(year): 13_000}}
    )
    assert sim.calculate("pension_tax_allowance", year)[0] == 0
    assert sim.calculate("income_tax", year)[0] == pytest.approx(
        186.40 * rate, abs=0.01
    )
