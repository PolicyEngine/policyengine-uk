"""Income tax attributable to Part 2 receipts in pension-age means tests."""

import numpy as np

from policyengine_uk.model_api import max_, min_, where
from policyengine_uk.utils.legacy_means_test_tax import (
    TAXED_BUT_NOT_COUNTED_BENEFITS,
    legacy_means_test_tax_split,
)
from policyengine_uk.utils.pension_credit import employed_earnings_sources
from policyengine_uk.variables.gov.dwp.pension_credit.pension_credit_earnings_income_tax import (
    PRE_CHARGE_TAX,
    limit_uncounted_benefit_tax,
    person_variable_with_inputs,
    price_uncounted_benefit_households,
    without_uncounted_benefits,
)

# Rebuild dependent bases on both sides of a comparison, even if supplied.
# In particular, supplied adjusted net income would otherwise fix net income.
# Keep the parent's tax, relief inputs and property allowance election.
TAX_BASES_AND_LIABILITY = (
    "taxable_pension_income",
    "miscellaneous_income_before_trading_allowance",
    "taxable_miscellaneous_income",
    "property_allowable_expenses",
    "property_receipts_within_allowance",
    "property_allowance_deduction_if_used",
    "property_allowance_deduction",
    "taxable_property_income",
    "taxable_savings_interest_income",
    "taxable_dividend_income",
    "net_income_before_trade_loss_relief",
    "net_income",
    "adjusted_net_income",
    "non_savings_income_after_allowances",
    "earned_taxable_income",
    "taxable_property_income_after_allowances",
    "non_savings_taxable_income",
    "received_allowances_savings_income",
    "received_allowances_dividend_income",
    "basic_rate_savings_income_pre_starter",
    "savings_starter_rate_income",
    "basic_rate_savings_income",
    "higher_rate_savings_income",
    "add_rate_savings_income",
    "taxed_savings_income",
    "taxed_dividend_income",
    "earned_income_tax",
    "property_income_tax",
    "savings_income_tax",
    "dividend_income_tax",
    "income_tax_pre_charges",
    PRE_CHARGE_TAX,
    "legacy_means_test_income_tax",
)


def retained_receipts(person, period, counted):
    """Keep known gross rent and shared expenses in proportion to profit.

    ITTOIA 2005 ss 783BD–783BF apply the property allowance to receipts.
    The profit tag does not identify expenses, so we assume the same margin
    on both shares. Receipts below profit are unknown on both branches.
    """
    if "property_income" not in counted:
        return counted
    profit = person("property_income", period)
    rent = person("property_rental_income", period)
    share = np.divide(
        counted["property_income"], profit, out=np.zeros_like(profit), where=profit > 0
    )
    return {**counted, "property_rental_income": where(rent >= profit, rent * share, 0)}


def calculated_tax(person, period, inputs, output=PRE_CHARGE_TAX):
    """Calculate tax for a hypothetical set of receipts without changing the parent."""
    tax = person_variable_with_inputs(
        person.simulation, period, inputs, output, recalculate=TAX_BASES_AND_LIABILITY
    )
    if output != PRE_CHARGE_TAX:
        return tax
    # As in calculated_income_tax.
    benefits = without_uncounted_benefits(person, period, inputs)
    if not benefits:
        return tax
    without = price_uncounted_benefit_households(
        person,
        period,
        {**inputs, **benefits},
        output,
        tax,
        recalculate=TAX_BASES_AND_LIABILITY,
    )
    return without + limit_uncounted_benefit_tax(person, period, tax - without)


def tax_on_disregarded_income(
    person, period, inputs, excluded, deductible, output=PRE_CHARGE_TAX
):
    """Remove only the tax added by the disregarded part of pension or miscellaneous income."""
    if not any((amount > 0).any() for amount in excluded.values()):
        return np.zeros_like(deductible)
    full = calculated_tax(person, period, inputs, output)
    reduced = {name: person(name, period) - amount for name, amount in excluded.items()}
    remaining = calculated_tax(person, period, {**inputs, **reduced}, output)
    # Cap at the person's own deduction, keeping signed changes to a
    # partner's tax, for example through Marriage Allowance.
    return min_(full - remaining, max_(0, deductible))


def _capital_tax(person, period):
    return legacy_means_test_tax_split(person, period)["capital_after_reductions"]


def part_2_legacy_income_tax(
    benunit,
    period,
    parameters,
    members,
    counted,
    pension,
    miscellaneous,
    adjustment=0,
):
    """Adjust the HB and Pension Credit deduction beneath earnings.

    The ordinary deduction already includes the extra tax earnings cause
    and tax on pensions and miscellaneous income. Remove the tax on excluded
    shares, then restore only the post-relief capital tax on retained receipts.
    ``adjustment`` is added to each person's ordinary deduction first.
    """
    person = benunit.members
    deductible = person("legacy_means_test_deducted_income_tax", period) + adjustment
    total = benunit.sum(deductible * members)
    if not counted:
        return total

    earnings = employed_earnings_sources(parameters, period) + [
        "self_employment_income"
    ]
    # The deduction already leaves out the tax on the uncounted benefits.
    inputs = dict.fromkeys(
        [*earnings, *TAXED_BUT_NOT_COUNTED_BENEFITS], np.zeros(person.count)
    )
    excluded = {
        "private_pension_income": pension * members,
        "miscellaneous_income": miscellaneous * members,
    }
    removed = tax_on_disregarded_income(
        person, period, inputs, excluded, deductible, "legacy_means_test_income_tax"
    )
    total -= max_(0, benunit.sum(removed * members))

    investments = {
        name: amount * members
        for name, amount in counted.items()
        if name != "miscellaneous_income"
    }
    has_investments = sum(investments.values()) > 0
    if has_investments.any():
        inputs.update(retained_receipts(person, period, investments))
        for name, amount in excluded.items():
            inputs[name] = person(name, period) - amount
        # Within a source the counted receipts take allowances first.
        tax = calculated_tax(person, period, inputs, _capital_tax)
        available = person(
            "legacy_means_test_uncounted_income_tax_without_earnings", period
        )
        total += benunit.sum(min_(tax, available) * has_investments)
    return total
