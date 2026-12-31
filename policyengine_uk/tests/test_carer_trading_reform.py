"""SI 1996/2745 reg 14(1) uses the carer's own full personal allowance."""

import numpy as np

from policyengine_uk.tests.test_pensioner_personal_allowance import (
    DATES,
    ORDINARY,
    PROPOSAL,
    household,
)


def test_pensioner_carer_trading_tax(cloned_uk_tax_benefit_system):
    carer = dict(age=70, self_employment_income=16_000, care_hours=40)
    for reform, tax in [
        (None, 686),
        (PROPOSAL, 0),
        ({**PROPOSAL, ORDINARY: {DATES: 21_000}}, 0),
    ]:
        # Trading profit is averaged over 365 days (reg 11), then
        # fractions of weekly pence are discarded (reg 5).
        for charges in (5_000, 5_392, 5_363.37, 5_362.85, 5_362.33):
            sim = household(
                dict(carer, carers_allowance_care_charges=charges), reform=reform
            )
            earnings = 16_000 - tax - charges
            np.testing.assert_allclose(
                sim.calculate("carers_allowance_earnings", 2026),
                earnings,
                atol=0.001,
                rtol=0,
            )
            np.testing.assert_allclose(
                sim.calculate("carers_allowance", 2026),
                86.45 * 52 if earnings * 7 < 204.01 * 365 else 0,
                atol=0.001,
                rtol=0,
            )


def test_working_age_partner_keeps_ordinary_allowance():
    # Both earn £16,000. Only the younger partner pays £686 tax and
    # £205.80 Class 4. Enter the default pension and director flags.
    facts = dict(
        self_employment_income=16_000,
        employee_pension_contributions=0,
        is_full_year_category_a_director=False,
    )
    for ages in [(40, 70), (70, 40)]:
        sim = household(*(dict(facts, age=age) for age in ages), reform=PROPOSAL)
        np.testing.assert_allclose(
            sim.calculate("carers_allowance_earnings", 2026),
            [16_000 if age == 70 else 16_000 - 686 - 205.80 for age in ages],
            atol=0.001,
            rtol=0,
        )
