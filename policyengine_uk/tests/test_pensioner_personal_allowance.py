"""Hand calculations for the proposed pensioner Personal Allowance."""

import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.utils.income_tax import personal_allowance_amount

PENSIONER = "gov.contrib.conservatives.pensioner_personal_allowance"
ORDINARY = "gov.hmrc.income_tax.allowances.personal_allowance.amount"
DATES = "2026-04-06.2028-04-05"
PROPOSAL = {PENSIONER: {DATES: 20_000}}


def household(*adults, year=2026, region="LONDON", reform=None):
    people = {
        f"p{i}": {
            name: {year: value}
            for name, value in {
                "state_pension": 0,
                "is_claimant_or_partner": True,
                **adult,
            }.items()
        }
        for i, adult in enumerate(adults)
    }
    members = list(people)
    return Simulation(
        situation={
            "people": people,
            "benunits": {
                "unit": {"members": members, "is_married": {year: len(adults) == 2}}
            },
            "households": {"home": {"members": members, "region": {year: region}}},
        },
        reform=reform,
    )


def test_pensioner_on_20000():
    adult = dict(age=70, private_pension_income=20_000)
    for year in (2026, 2027):
        baseline = household(adult, year=year)
        proposed = household(adult, year=year, reform=PROPOSAL)
        assert baseline.calculate("personal_allowance", year)[0] == 12_570
        assert baseline.calculate("income_tax", year)[0] == 1_486
        tax = proposed.calculate("income_tax", year)[0]
        assert tax == 0
        assert proposed.calculate("personal_allowance", year)[0] == 20_000


@pytest.mark.parametrize(
    "age, income, allowance, tax",
    [
        (45, 20_000, 12_570, 1_486),
        (70, 10_000, 20_000, 0),
        (70, 30_000, 20_000, 2_000),
        # £5,000 taper. Tax on £95,000 plus the £200 Winter Fuel Payment
        # charge (SI 2025/969 reg 3(1), ITEPA 2003 s. 681I).
        (70, 110_000, 15_000, 37_700 * 0.2 + 57_300 * 0.4 + 200),
    ],
)
def test_income_and_taper(age, income, allowance, tax):
    sim = household(dict(age=age, private_pension_income=income), reform=PROPOSAL)
    assert sim.calculate("personal_allowance", 2026)[0] == allowance
    assert sim.calculate("income_tax", 2026)[0] == tax
    if income == 110_000:
        assert (
            sim.calculate("income_tax_before_winter_fuel_payment_charge", 2026)[0]
            == 30_460
        )


def test_one_day_under_state_pension_age():
    # Pensions Act 1995 Sch 4: this cohort reaches 66 on its birthday.
    sim = household(
        dict(age=66, date_of_birth=19591006),
        dict(age=65, date_of_birth=19591007),
        year=2025,
        reform={PENSIONER: {"2025-04-06.2026-04-05": 20_000}},
    )
    np.testing.assert_array_equal(
        sim.calculate("personal_allowance", 2025), [20_000, 12_570]
    )


def test_scotland():
    # £1,000 in the Scottish starter band.
    sim = household(
        dict(age=70, private_pension_income=21_000), region="SCOTLAND", reform=PROPOSAL
    )
    assert sim.calculate("income_tax", 2026)[0] == 190


def test_mixed_age_marriage_allowance():
    sim = household(
        dict(age=70, private_pension_income=17_000),
        dict(age=55, employment_income=30_000),
        reform=PROPOSAL,
    )
    # The pensioner can give up £2,000 tax-free. The spouse saves £400.
    np.testing.assert_array_equal(
        sim.calculate("marriage_allowance_transferable_amount", 2026), [2_000, 1_260]
    )
    np.testing.assert_array_equal(
        sim.calculate("personal_allowance", 2026), [18_000, 12_570]
    )
    np.testing.assert_array_equal(sim.calculate("income_tax", 2026), [0, 3_086])


@pytest.mark.parametrize("proposal", [None, 9_000])
def test_ordinary_allowance_cut(proposal):
    reform = {ORDINARY: {DATES: 10_000}}
    if proposal is not None:
        reform[PENSIONER] = {DATES: proposal}
    sim = household(dict(age=70), reform=reform)
    assert sim.calculate("personal_allowance", 2026)[0] == 10_000


def test_default_returns_ordinary_amount_unchanged():
    parameters = household(dict(age=70)).tax_benefit_system.parameters
    amounts = parameters.gov.hmrc.income_tax.allowances.personal_allowance.amount
    last_year = max(int(entry.instant_str[:4]) for entry in amounts.values_list)
    for year in range(2015, last_year + 1):
        gov = parameters(str(year)).gov
        ordinary = gov.hmrc.income_tax.allowances.personal_allowance.amount
        # Both calculations keep the exact original scalar, with no age lookup.
        assert personal_allowance_amount(None, year, gov) is ordinary


@pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
@pytest.mark.parametrize("amount, tax", [(12_800, 77.28), (13_000, 37.28)])
@pytest.mark.parametrize("state_pension", [0, 13_036.40])
def test_pension_tax_allowance_uses_untapered_amount(amount, tax, state_pension):
    # At £150 above the full new State Pension the £50 withdrawal
    # exhausts both maxima (£48 and £8). Only basic-rate tax remains.
    adult = dict(
        age=70,
        state_pension=state_pension,
        private_pension_income=13_186.40 - state_pension,
    )
    for parameter in (ORDINARY, PENSIONER):
        sim = household(adult, year=2027, reform={parameter: {DATES: amount}})
        assert sim.calculate("income_tax", 2027)[0] == pytest.approx(tax, abs=0.005)
        assert sim.calculate("pension_tax_allowance", 2027)[0] == 0


@pytest.mark.parametrize(
    "child_age, rate, transfer, remaining, tax",
    [
        # Outside the expansion, s. 55B still transfers 10% of £20,000.
        (None, 1, 2_000, 18_000, 3_086),
        # A 15% election or full transfer of unused allowance saves £600.
        (4, 0.15, 3_000, 17_000, 2_886),
        (4, 1, 0, 20_000, 2_886),
    ],
)
@pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
def test_cps_marriage_allowance(child_age, rate, transfer, remaining, tax):
    from policyengine_uk.tests.test_cps_marriage_tax_reforms import (
        EXPANDED,
        changes,
        couple,
    )

    pensioner = dict(age=70, private_pension_income=17_000, state_pension=0)
    spouse = dict(age=55, employment_income=30_000)
    sim = Simulation(
        situation=couple(2026, pensioner, spouse, child_age=child_age),
        reform={**PROPOSAL, **changes({**EXPANDED, "expanded_ma.ma_rate": rate})},
    )
    assert sim.calculate("marriage_allowance_transferable_amount", 2026)[0] == transfer
    assert sim.calculate("personal_allowance", 2026)[0] == remaining
    assert sim.calculate("income_tax", 2026)[1] == tax


@pytest.mark.parametrize("pension", [0, 7_429.99, 7_430, 7_430.01, 8_000])
def test_cps_full_transfer_out_of_a_supplied_total(pension):
    # The supplied £11,310 already holds the £1,260 given under s. 55B. The
    # setting doesn't raise a supplied total, so the full transfer gives only
    # what the pension leaves of £12,570, and the pensioner owes no tax.
    from policyengine_uk.tests.test_cps_marriage_tax_reforms import (
        BASELINE_DEBIT,
        EXPANDED,
        changes,
        couple,
    )

    pensioner = dict(age=70, private_pension_income=pension, state_pension=0)
    spouse = dict(age=55, employment_income=30_000)
    sim = Simulation(
        situation=couple(2026, pensioner, spouse),
        reform={**PROPOSAL, **changes(EXPANDED)},
    )
    sim.set_input("allowances", 2026, [11_310, 12_570, 12_570])
    sim.set_input("makes_marriage_allowance_election", 2026, [True, False, False])
    sim.set_input("marriage_allowance_transferable_amount", 2026, [1_260] * 3)
    sim.set_input(BASELINE_DEBIT, 2026, [1_260, 0, 0])
    given = 12_570 - pension
    assert sim.calculate("income_tax", 2026) == pytest.approx(
        [0, 0.2 * (30_000 - 12_570 - given), 0], abs=0.01
    )
