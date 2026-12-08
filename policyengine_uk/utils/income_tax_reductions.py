"""Step 6 of the Income Tax calculation (ITA 2007 s. 23): tax reductions."""

from policyengine_core.model_api import max_

from policyengine_uk.utils.income_tax import add_with_statutory_marriage_allowance


def add_step_6_reductions(person, period, names):
    """Sum Step 6 amounts, with the CPS mask applied to Marriage Allowance."""
    return add_with_statutory_marriage_allowance(
        person, period, names, "marriage_allowance_tax_reduction"
    )


def earlier_tax_reductions(income_tax, name: str) -> list:
    """The tax reductions listed before ``name`` in step_6_tax_reductions.

    ITA 2007 s. 29(2)-(3) allows each reduction only so far as there is Step 5
    tax left after the reductions already deducted. The order does not change
    their total, so the model deducts them in list order: each capped reduction
    takes the tax the ones before it leave. A reduction not in the list (a
    reform has removed it) comes after every listed one.
    """
    subtractions = list(income_tax.step_6_tax_reductions)
    if name in subtractions:
        return subtractions[: subtractions.index(name)]
    return subtractions


def tax_left_after_earlier_reductions(person, period, income_tax, name):
    """The Step 5 tax that remains for this Step 6 reduction."""
    earlier = earlier_tax_reductions(income_tax, name)
    deducted = add_step_6_reductions(person, period, earlier)
    return max_(0, person("income_tax_pre_charges", period) - deducted)
