"""How the legacy means tests split a person's Step 4 tax and Step 6 reductions.

``legacy_means_test_income_tax`` and ``rent_a_room_income_tax_after_reductions``
both read this split, so the two cannot share the reductions differently.
"""

import numpy as np

from policyengine_uk.model_api import add, max_, min_, where


def _rent_tax_from_trust_payments(person, period, rent_a_room_tax):
    """The part of the rent-a-room tax that payments from trusts cause.

    Income tax charges rent above the payments, so they can use up the
    allowance or band that the rent would have had. Take the payments out from
    beneath the rent, with the allowances as they stand.
    """
    # Imported here because that module imports this one.
    from policyengine_uk.variables.gov.dwp.pension_credit.pension_credit_earnings_income_tax import (
        person_variable_with_inputs,
    )

    payments = person("discretionary_trust_income", period)
    if not ((payments > 0) & (rent_a_room_tax > 0)).any():
        return np.zeros_like(rent_a_room_tax)
    income = max_(0, person("non_savings_income_after_allowances", period) - payments)
    rent = min_(person("taxable_property_income_after_allowances", period), income)
    property_tax = person("property_income_tax", period)
    property_tax_alone = person_variable_with_inputs(
        person.simulation,
        period,
        {
            "non_savings_income_after_allowances": income,
            "taxable_property_income_after_allowances": rent,
        },
        "property_income_tax",
    )
    share = np.divide(
        property_tax - property_tax_alone,
        property_tax,
        out=np.zeros_like(property_tax, dtype=float),
        where=property_tax > 0,
    )
    return where(payments > 0, rent_a_room_tax * np.clip(share, 0, 1), 0)


def legacy_means_test_tax_split(person, period, *, earned_income_first=False):
    """Split the Step 4 tax and Step 6 reductions between counted income and
    income from capital.

    Counted income carries the tax on earnings, pensions and taxable benefits
    (``earned_income_tax``) and the tax on taxable rent-a-room income
    (``rent_a_room_income_tax``). Income from capital carries the tax on
    savings, dividends and the rest of property income. The residential
    finance-cost reduction comes off the tax on property income left on the
    capital side, and no further: any excess joins the general reductions,
    which the formula shares in proportion to the Step 4 tax left on each side.

    ``trust_after_reductions`` is the tax on payments from discretionary trusts
    (``discretionary_trust_income_tax``) and the rent-a-room tax the payments
    cause, after their share of the general reductions. It is part of
    ``counted``, and the tests that disregard the payments take it out.
    ``rent_a_room_after_reductions`` leaves the tax the payments cause out.
    """
    rent_a_room_tax = person("rent_a_room_income_tax", period)
    property_tax = person("property_income_tax", period)
    earned_tax = person("earned_income_tax", period)
    counted = earned_tax + rent_a_room_tax
    rent_tax_from_trust = _rent_tax_from_trust_payments(person, period, rent_a_room_tax)
    own_rent_tax = rent_a_room_tax - rent_tax_from_trust
    trust_tax = (
        min_(person("discretionary_trust_income_tax", period), earned_tax)
        + rent_tax_from_trust
    )
    capital_property_tax = max_(0, property_tax - rent_a_room_tax)
    capital = (
        add(person, period, ["savings_income_tax", "dividend_income_tax"])
        + capital_property_tax
    )
    before_reductions = counted + capital
    reductions = min_(person("income_tax_reductions", period), before_reductions)
    finance_cost_relief = min_(
        person("property_finance_cost_relief", period),
        min_(capital_property_tax, reductions),
    )
    general_reductions = reductions - finance_cost_relief
    capital_after_relief = capital - finance_cost_relief
    tax_after_relief = before_reductions - finance_cost_relief

    if earned_income_first:
        # Welsh working-age CTR has already applied reductions to tax on
        # earnings, pensions and benefits. Share only the unused balance
        # between rent and income from capital.
        general_reductions = max_(0, general_reductions - earned_tax)
        tax_after_relief = rent_a_room_tax + capital_after_relief

    def share(tax):
        return np.divide(
            tax,
            tax_after_relief,
            out=np.zeros_like(tax_after_relief, dtype=float),
            where=tax_after_relief > 0,
        )

    return dict(
        rent_a_room_tax=rent_a_room_tax,
        counted=counted,
        capital=capital,
        before_reductions=before_reductions,
        reductions=reductions,
        finance_cost_relief=finance_cost_relief,
        general_reductions=general_reductions,
        capital_after_relief=capital_after_relief,
        capital_after_reductions=capital_after_relief
        - general_reductions * share(capital_after_relief),
        rent_a_room_after_reductions=own_rent_tax
        - general_reductions * share(own_rent_tax),
        trust_after_reductions=trust_tax - general_reductions * share(trust_tax),
    )
