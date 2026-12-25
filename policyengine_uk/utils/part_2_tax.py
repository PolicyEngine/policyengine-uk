"""Income tax attributable to Part 2 receipts in pension-age means tests."""

from functools import wraps

import numpy as np

from policyengine_uk.model_api import WEEKS_IN_YEAR, max_, min_, where
from policyengine_uk.utils.income_tax import supplied_tax_input
from policyengine_uk.utils.part_2_capital import (
    council_part_2_income,
    ctr_part_2_income,
    part_2_capital_income_components,
    part_2_capital_total,
)
from policyengine_uk.utils.legacy_means_test_tax import legacy_means_test_tax_split
from policyengine_uk.utils.pension_credit import employed_earnings_sources
from policyengine_uk.variables.gov.dwp.pension_credit.pension_credit_earnings_income_tax import (
    NO_EARNINGS,
    NO_WAGES,
    PRE_CHARGE_TAX,
    person_variable_with_inputs,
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


def counted_income_formula(scheme):
    """Evaluate a benefit unit's tax or net earnings on its counted receipts."""

    def decorate(formula):
        @wraps(formula)
        def calculate(benunit, period, parameters):
            return on_counted_income(
                benunit,
                period,
                parameters,
                scheme,
                lambda unit: formula(unit, period, parameters),
            )

        return calculate

    return decorate


def on_counted_income(
    benunit, period, parameters, scheme, output, *, miscellaneous=None
):
    """Price all deductions on one branch, keeping gross benefit income unchanged.

    Remove the disregarded receipts before assigning tax to wages, rents or
    either partner. The Part 2 pension share retains its separate rule below
    earnings. Income Support counts the supplement in social security income.
    """
    person = benunit.members
    p = parameters(period).gov
    council = scheme == "council_tax_reduction"
    members = person(
        "is_council_tax_reduction_applicant_or_partner"
        if council
        else "is_claimant_or_partner",
        period,
    )
    allowance = max_(0, person("widowed_parents_allowance", period))
    if council:
        limit = p.local_authorities.council_tax_reduction.income_disregards.widowed_parents_allowance
        country = person.household("country", period)
        # Outside Great Britain the generic calculation omits the whole award.
        limit = where(
            country == country.possible_values.NORTHERN_IRELAND, np.inf, limit
        )
    elif scheme == "pension_credit":
        limit = p.dwp.pension_credit.income.widowed_parents_allowance_disregard
    elif scheme == "housing_benefit":
        limit = p.dwp.housing_benefit.means_test.widowed_parents_allowance_disregard
    else:
        limit = p.dwp.income_support.means_test.widowed_parents_allowance_disregard

    excluded = {"widowed_parents_allowance": min_(allowance, limit * WEEKS_IN_YEAR)}
    if scheme != "income_support":
        excluded["scottish_carer_supplement"] = person(
            "scottish_carer_supplement", period
        )
    if miscellaneous is None and person("part_2_capital_income", period).any():
        if scheme == "housing_benefit":
            _, _, miscellaneous = council_part_2_income(
                benunit,
                period,
                members,
                benunit("housing_benefit_pension_age_regulations_apply", period),
                part_2_capital_total(benunit, period, members),
                "part_2_capital_income_disregarded_for_housing_benefit",
            )
        else:
            matched, _, _ = part_2_capital_income_components(person, period)
            miscellaneous = matched.get("miscellaneous_income", 0)
            if council:
                counted, _ = ctr_part_2_income(benunit, period)
                miscellaneous = miscellaneous - counted.get("miscellaneous_income", 0)
    if miscellaneous is not None:
        excluded["miscellaneous_income"] = miscellaneous
    inputs = {
        name: person(name, period) - amount * members
        for name, amount in excluded.items()
        if (amount * members > 0).any()
    }
    if not inputs:
        return output(benunit)

    if "widowed_parents_allowance" in inputs:
        # The full award has already displaced overlapping carer benefits.
        # A tax disregard must not restore any of those payments.
        for name in ("carers_allowance", "carer_support_payment"):
            inputs[name] = person(name, period)

    if council and "miscellaneous_income" in inputs:
        # Prevent the pensioner calculation from matching the removed tag
        # again to ordinary receipts, or using its payment disregard twice.
        removed = miscellaneous * members
        inputs["part_2_capital_income"] = (
            person("part_2_capital_income", period) - removed
        )
        for name in (
            "part_2_capital_income_disregarded",
            "part_2_capital_income_disregarded_for_council_tax_reduction",
        ):
            inputs[name] = max_(0, person(name, period) - removed)

    adjusted = _assess_tax(benunit, period, inputs, output)
    # A branch rebuilds supplied tax bases for the whole array. Keep the
    # original assessment in every unaffected benefit unit, including overrides.
    changed = person.benunit.any(
        np.logical_or.reduce([(amount > 0) & members for amount in excluded.values()])
    )
    if changed.all():
        return adjusted
    original = output(benunit)
    units = benunit.any(changed)
    if isinstance(adjusted, tuple):
        return tuple(
            where(units, new, old) for new, old in zip(adjusted, original, strict=True)
        )
    return where(
        changed if len(adjusted) == person.count else units, adjusted, original
    )


def _assess_tax(benunit, period, inputs, output):
    person = benunit.members
    # A supplied liability can differ from the model. Carry only the
    # difference across, so supplying the calculated value is a no-op.
    liabilities = (
        PRE_CHARGE_TAX,
        NO_WAGES,
        NO_EARNINGS,
        "legacy_means_test_uncounted_income_tax_without_earnings",
        "legacy_means_test_deducted_income_tax",
    )
    recalculate = (
        *TAX_BASES_AND_LIABILITY,
        "social_security_income",
        "taxable_social_security_income",
        *liabilities[1:],
    )
    supplied = {
        name: value
        for name in liabilities
        if (value := supplied_tax_input(person, name, period)) is not None
    }
    if supplied:

        def baseline(people, period):
            return {name: people(name, period) for name in supplied}

        full = person_variable_with_inputs(
            person.simulation, period, {}, baseline, recalculate=recalculate
        )

        differences = {
            name: value - full[name]
            for name, value in supplied.items()
            if (value != full[name]).any()
        }
        if differences:
            reduced = person_variable_with_inputs(
                person.simulation, period, inputs, baseline, recalculate=recalculate
            )
            inputs.update(
                {
                    # Preserve genuine negative assessments, but don't invent
                    # a credit that offsets another member's tax deduction.
                    name: max_(
                        reduced[name] + delta,
                        min_(0, min_(reduced[name], supplied[name])),
                    )
                    for name, delta in differences.items()
                }
            )

    def assess(people, period):
        # UK Simulation decodes enum inputs to strings outside a calculation.
        # Record this callback as part of the calling formula on the branch.
        branch = people.simulation
        tracer = branch.tracer
        tracer.record_calculation_start(
            person.simulation.tracer.stack[-1]["name"], period, branch.branch_name
        )
        try:
            return output(branch.populations["benunit"])
        finally:
            tracer.record_calculation_end()

    return person_variable_with_inputs(
        person.simulation, period, inputs, assess, recalculate=recalculate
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
    return person_variable_with_inputs(
        person.simulation, period, inputs, output, recalculate=TAX_BASES_AND_LIABILITY
    )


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


def part_2_legacy_income_tax(benunit, period, parameters, members, counted, pension):
    """Adjust the HB and Pension Credit deduction beneath earnings.

    The ordinary deduction already includes the extra tax earnings cause
    and tax on counted miscellaneous income. Keep the pension share adjustment
    below earnings and restore the post-relief tax on retained capital receipts.
    """
    person = benunit.members
    deductible = person("legacy_means_test_deducted_income_tax", period)
    total = benunit.sum(deductible * members)
    if not counted:
        return total

    earnings = employed_earnings_sources(parameters, period) + [
        "self_employment_income"
    ]
    inputs = dict.fromkeys(earnings, np.zeros(person.count))
    excluded = {"private_pension_income": pension * members}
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
