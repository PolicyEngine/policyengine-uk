"""Income tax attributable to Part 2 receipts in pension-age means tests."""

import numpy as np

from policyengine_uk.model_api import max_, min_, where
from policyengine_uk.utils.household_subset import household_subset
from policyengine_uk.utils.income_tax import (
    CPS_RESTORED_STATUTORY_DEBIT,
    cps_debit_for_comparison,
    supplied_tax_input,
)
from policyengine_uk.utils.legacy_means_test_tax import (
    TAXED_BUT_NOT_COUNTED_BENEFITS,
    legacy_means_test_tax_split,
)
from policyengine_uk.utils.pension_credit import employed_earnings_sources
from policyengine_uk.variables.gov.dwp.pension_credit.pension_credit_earnings_income_tax import (
    NO_EARNINGS,
    PRE_CHARGE_TAX,
    adjusted_assessment,
    earnings_sources,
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
    return {
        **counted,
        "property_rental_income": where(rent >= profit, rent * share, 0),
        # The counted profit is already net of any business that made a loss.
        "overseas_property_income": np.zeros_like(profit),
    }


def _payroll_assessments(person, period, parameters, fixed):
    """Price both without-earnings amounts before fixing the outer allowances."""
    zero = np.zeros(person.count)
    without = dict.fromkeys(earnings_sources(parameters, period, NO_EARNINGS), zero)
    election = "makes_marriage_allowance_election"
    varying = (
        "personal_allowance",
        "savings_allowance",
        "pension_contributions_relief",
    )

    def allowances(people, year):
        return {name: people(name, year) for name in varying}

    # Start from the actual receipts, including the car, pension share and
    # supplement. Genuine inputs survive. Only earnings and profit go away.
    recovered = _assess_tax(
        person, period, {**without, election: fixed[election]}, allowances
    )
    excluded = "legacy_means_test_uncounted_income_tax_without_earnings"

    def assessments(people, year):
        return {
            NO_EARNINGS: people(PRE_CHARGE_TAX, year),
            excluded: people(excluded, year),
        }

    # Apply those allowances to the same counted receipts as the outer tax.
    amounts = _assess_tax(
        person, period, {**fixed, **without, **recovered}, assessments
    )
    supplied = supplied_tax_input(person, NO_EARNINGS, period)
    if supplied is not None:
        amounts[NO_EARNINGS] = supplied
    return amounts


def calculated_tax(
    person,
    period,
    inputs,
    output=PRE_CHARGE_TAX,
    *,
    keep_reliefs=False,
    payroll_parameters=None,
):
    """Calculate tax for a hypothetical set of receipts without changing the parent."""
    if np.any(keep_reliefs):
        # HB (SPC) reg 33(12) disregards tax payable on counted income.
        # Keep ITA 2007 ss.35 and 55B allowances and the Pension Tax
        # Allowance taper base, but let Step 6 cap relief at the new tax.
        fixed = {
            **inputs,
            "personal_allowance": person("personal_allowance", period),
            "marriage_allowance": person("marriage_allowance", period),
            "makes_marriage_allowance_election": person(
                "makes_marriage_allowance_election", period
            ),
            "total_income": person("total_income", period),
        }
        # Resolve the debit before the held personal allowance looks supplied.
        debit = cps_debit_for_comparison(person, period)
        if debit is not None:
            fixed[CPS_RESTORED_STATUTORY_DEBIT] = debit
        if payroll_parameters is not None:
            # HB payroll only. Keep the actual donor charge and MCA recipient
            # even if the counted pension alone would change either of them.
            for name in (
                "gift_aid_charge",
                "married_couples_allowance_from_claim",
                "savings_allowance",
                "pension_contributions_relief",
            ):
                fixed[name] = person(name, period)
            fixed.update(
                dict.fromkeys(TAXED_BUT_NOT_COUNTED_BENEFITS, np.zeros(person.count))
            )
            fixed.update(
                _payroll_assessments(person, period, payroll_parameters, fixed)
            )
        tax = _assess_tax(person, period, fixed, output)
        if np.all(keep_reliefs):
            return tax
        # Other families in the batch keep their usual assessment.
        return where(keep_reliefs, tax, _assess_tax(person, period, inputs, output))
    return _assess_tax(person, period, inputs, output)


def _assess_tax(person, period, inputs, output):
    tax = person_variable_with_inputs(
        person.simulation, period, inputs, output, recalculate=TAX_BASES_AND_LIABILITY
    )
    if output == PRE_CHARGE_TAX:
        tax = adjusted_assessment(person, period, inputs, tax, TAX_BASES_AND_LIABILITY)
    return tax


def tax_on_disregarded_income(
    person,
    period,
    inputs,
    excluded,
    deductible,
    output=PRE_CHARGE_TAX,
    *,
    keep_reliefs=False,
    earnings=(),
):
    """Remove only the tax added by the disregarded part of pension or miscellaneous income."""
    if not any((amount > 0).any() for amount in excluded.values()):
        return np.zeros_like(deductible)
    full = calculated_tax(person, period, inputs, output, keep_reliefs=keep_reliefs)
    reduced = {name: person(name, period) - amount for name, amount in excluded.items()}
    remaining = calculated_tax(
        person, period, {**inputs, **reduced}, output, keep_reliefs=keep_reliefs
    )
    removed = full - remaining
    if np.any(keep_reliefs) and earnings:
        working = keep_reliefs & np.logical_or.reduce(
            [person(name, period) != 0 for name in earnings]
        )
        if working.any():
            # A reduction used against wages can mask the share's tax when
            # wages are nil. Keep earnings on both sides too, but never
            # price the share above its Step 5 tax beneath earnings.
            with household_subset(
                person.simulation, "hb_pension_tax", working
            ) as homes:
                people = homes.simulation.populations["person"]
                retained = {k: homes.take(v) for k, v in reduced.items()}
                without = {k: homes.take(v) for k, v in inputs.items()}
                with_pay = {k: v for k, v in without.items() if k not in earnings}

                def difference(receipts, variable):
                    return calculated_tax(
                        people, period, receipts, variable, keep_reliefs=True
                    ) - calculated_tax(
                        people,
                        period,
                        {**receipts, **retained},
                        variable,
                        keep_reliefs=True,
                    )

                cap = homes.expand(difference(without, "income_tax_pre_charges"))
                paid = homes.expand(difference(with_pay, output))
                removed = where(working, min_(cap, max_(removed, paid)), removed)
            # Tax that the employer took from the wages is no tax on the share
            # (HB (SPC) reg 34(2)(a), 36(2)(a) in Great Britain), also where the
            # means test can't use the report for the wages themselves.
            # Statutory sick and parental pay count as wages here (NI
            # reg 33(1)(h) and (i), GB reg 35(1)(h) and (i)).
            reported = person("employment_income_tax_paid", period)
            has_report = working & (reported >= 0)
            has_report &= (person("employment_income", period) > 0) | (
                person("employment_benefits", period) > 0
            )
            on_other_income = max_(0, deductible - reported)
            removed = where(has_report, min_(removed, on_other_income), removed)
    # Cap at the person's own deduction, keeping signed changes to a
    # partner's tax, for example through Marriage Allowance.
    return min_(removed, max_(0, deductible))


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
    *,
    housing_benefit=False,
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
    keep_reliefs = False
    if housing_benefit and (excluded["private_pension_income"] > 0).any():
        # GB reg 33(12) and NI reg 31(11). An election affects both spouses.
        keep_reliefs = benunit.project(
            benunit.any(excluded["private_pension_income"] > 0)
        )
    removed = tax_on_disregarded_income(
        person,
        period,
        inputs,
        excluded,
        deductible,
        "legacy_means_test_income_tax",
        keep_reliefs=keep_reliefs,
        earnings=earnings,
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
        tax = calculated_tax(
            person, period, inputs, _capital_tax, keep_reliefs=keep_reliefs
        )
        available = person(
            "legacy_means_test_uncounted_income_tax_without_earnings", period
        )
        total += benunit.sum(min_(tax, available) * has_investments)
    return total
