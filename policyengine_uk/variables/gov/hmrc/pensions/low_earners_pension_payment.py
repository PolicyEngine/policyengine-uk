from policyengine_uk.model_api import *
from policyengine_uk.utils.household_subset import household_subset
from policyengine_uk.utils.income_tax import (
    employee_pension_relief,
    uses_welsh_income_tax,
    welsh_income_tax_scale,
)
from policyengine_uk.utils.income_tax_reductions import add_step_6_reductions
from policyengine_uk.variables.gov.dwp.pension_credit.pension_credit_earnings_income_tax import (
    person_variable_with_inputs,
)

# s. 193A(2)(b)(i): the relief is measured without these reductions for
# married couples and civil partners (ITA 2007 Part 3 Chapters 3 and 3A).
MARRIAGE_REDUCTIONS = ("capped_mcad", "marriage_allowance_tax_reduction")
# Choices the model makes from the tax position. They stay as made when tax is
# worked out again without the contributions.
CHOICES = (
    "makes_marriage_allowance_election",
    "marriage_allowance_relinquished",
    "uses_property_allowance",
)


def reductions_without_marriage(person, period):
    """The Step 6 tax reductions other than those for married couples."""
    parameters = person.simulation.tax_benefit_system.parameters
    names = [
        name
        for name in parameters(period).gov.hmrc.income_tax.step_6_tax_reductions
        if name not in MARRIAGE_REDUCTIONS
    ]
    if not names:
        return np.zeros(person.count)
    return max_(0, add_step_6_reductions(person, period, names))


def tax_without_marriage_reductions(person, period):
    """Income tax after Step 6, without the reductions for married couples."""
    return max_(
        0,
        person("income_tax_pre_charges", period)
        - reductions_without_marriage(person, period),
    )


def relief_at_source_rate(person, period, parameters):
    """The basic rate of the person's nation, and the taxable income up to
    which a lower rate applies (the Scottish starter band)."""
    rates = parameters(period).gov.hmrc.income_tax.rates
    basic = rates.uk.rates[0]
    rate = where(
        uses_welsh_income_tax(person, period),
        welsh_income_tax_scale(rates).rates[0],
        basic,
    )
    scotland = rates.scotland.rates
    starter = len(scotland.rates) > 1 and scotland.rates[1] > scotland.rates[0]
    scottish = person("pays_scottish_income_tax", period)
    return (
        where(scottish, scotland.rates[1 if starter else 0], rate),
        where(scottish & starter, scotland.thresholds[1] if starter else 0, 0),
    )


class low_earners_pension_payment(Variable):
    value_type = float
    entity = Person
    label = "Low earner's pension payment"
    documentation = (
        "The payment HMRC makes, from 2024-25, to people whose employee "
        "pension contributions got less relief under a net pay arrangement "
        "than relief at source would have given (FA 2004 s. 193A). It is the "
        "basic rate on the relieved contributions, less the income tax they "
        "saved. The tax saved is measured before the married couple's and "
        "Marriage Allowance reductions (s. 193A(2)(b)). Relief at source "
        "would also raise the rate limits of someone paying the higher rate "
        "(Step 3), but net pay always saves that person at least as much, so "
        "they get no payment. The payment is not taxable and does not count "
        "for benefits. HMRC pays it after the tax year; the model counts it "
        "in the year of the contributions, and assumes that everyone claims "
        "it. Community investment tax relief, which s. 193A(2)(b)(ii) also "
        "leaves out, is not separate from other_tax_credits."
    )
    definition_period = YEAR
    unit = GBP
    reference = [
        dict(
            title="Finance Act 2004 s. 193A",
            href="https://www.legislation.gov.uk/ukpga/2004/12/section/193A",
        ),
        dict(
            title="The Registered Pension Schemes (Net Pay Arrangements) Regulations 2026",
            href="https://www.legislation.gov.uk/uksi/2026/671/made",
        ),
        dict(
            title="Low earner's pension payment: what you need to know",
            href="https://www.gov.uk/government/publications/low-earners-pension-payment/low-earners-pension-payment-what-you-need-to-know",
        ),
    ]

    def formula(person, period, parameters):
        nil = np.zeros(person.count)
        p = parameters(period).gov.hmrc.pensions.low_earners_pension_payment
        if (
            not p.in_effect
            or not (person("employee_pension_contributions", period) > 0).any()
        ):
            return nil
        contributions = employee_pension_relief(person, period, parameters)
        rate, lower_rate_limit = relief_at_source_rate(person, period, parameters)
        relief_at_source = rate * contributions
        # Someone left with income taxed at the basic rate or above after the
        # contributions, and with no tax reduction to waste, saved at least
        # the basic rate on every pound. Nobody else needs a second
        # calculation of tax.
        may_be_paid = (relief_at_source > 0) & (
            (person("earned_taxable_income", period) <= lower_rate_limit)
            | (reductions_without_marriage(person, period) > 0)
        )
        if not may_be_paid.any():
            return nil
        held = {name: person(name, period) for name in CHOICES}
        other_relief = person("pension_contributions_relief", period) - contributions
        with household_subset(
            person.simulation, "low_earners_pension_payment", may_be_paid
        ) as homes:
            inputs = {name: homes.take(value) for name, value in held.items()}
            # Take away the net pay contributions and their relief alone:
            # contributions relieved at source keep the relief they had.
            inputs["employee_pension_contributions"] = homes.take(nil)
            inputs["pension_contributions_relief"] = homes.take(other_relief)
            tax_without_relief = homes.expand(
                person_variable_with_inputs(
                    homes.simulation, period, inputs, tax_without_marriage_reductions
                )
            )
        tax_saved = max_(
            0, tax_without_relief - tax_without_marriage_reductions(person, period)
        )
        # Whole pence, so float32 rounding in the two taxes is not paid out.
        return np.round(where(may_be_paid, max_(0, relief_at_source - tax_saved), 0), 2)
