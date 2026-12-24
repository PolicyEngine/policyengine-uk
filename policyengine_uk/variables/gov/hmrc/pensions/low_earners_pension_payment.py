from policyengine_uk.model_api import *
from policyengine_uk.utils.household_subset import household_subset
from policyengine_uk.utils.income_tax import (
    employee_pension_relief,
    statutory_marriage_allowance_value,
    uses_welsh_income_tax,
    welsh_income_tax_scale,
)
from policyengine_uk.utils.income_tax_reductions import add_step_6_reductions
from policyengine_uk.variables.gov.dwp.pension_credit.pension_credit_earnings_income_tax import (
    person_variable_with_inputs,
)

# s. 193A(2)(b)(i): one measure of the relief leaves out the reduction for the
# married couple's allowance (ITA 2007 Part 3 Chapter 3). The Marriage
# Allowance is in Chapter 3A, which the section does not name, so it counts.
EXCLUDED_REDUCTIONS = ("capped_mcad",)
MARRIAGE_ALLOWANCE = "marriage_allowance_tax_reduction"
# Choices the model makes from the tax position. They stay as made when tax is
# worked out again without the contributions.
CHOICES = (
    "makes_marriage_allowance_election",
    "marriage_allowance_relinquished",
    "uses_property_allowance",
)


def tax_reductions(person, period, excluded=()):
    """The Step 6 tax reductions other than those in ``excluded``."""
    parameters = person.simulation.tax_benefit_system.parameters
    names = [
        name
        for name in parameters(period).gov.hmrc.income_tax.step_6_tax_reductions
        if name not in excluded
    ]
    if not names:
        return np.zeros(person.count)
    reductions = add_step_6_reductions(person, period, names)
    if MARRIAGE_ALLOWANCE in names:
        # An election held as made skips the recipient's income conditions
        # (ITA 2007 s. 55B(2)), which the contributions can change.
        reductions = reductions - statutory_marriage_allowance_value(
            person, MARRIAGE_ALLOWANCE, period
        ) * ~person("meets_marriage_allowance_income_conditions", period)
    return max_(0, reductions)


def tax_measures(person, period):
    """Income tax after Step 6, as it is and without the married couple's
    allowance: s. 193A(2)(a) and (b)."""
    tax = person("income_tax_pre_charges", period)
    return (
        max_(0, tax - tax_reductions(person, period)),
        max_(0, tax - tax_reductions(person, period, EXCLUDED_REDUCTIONS)),
    )


def higher_rate_position(person, period):
    """Income that the higher or additional rate can reach, the Personal
    Allowance, and Income Tax at Step 5."""
    # The property rates of 2027-28 are not the rates s. 192(4) names.
    income = person("earned_taxable_income", period)
    if period.start.year < 2027:
        income = person("non_savings_taxable_income", period)
    return (
        income,
        person("personal_allowance", period),
        person("income_tax_pre_charges", period),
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
        "saved. The tax saved is the higher of the actual figure and the "
        "figure without the married couple's allowance (s. 193A(2)). For "
        "someone taxed at the higher or additional rate, relief at source "
        "also includes the tax saved by raising their rate limits (Step 3; "
        "s. 192(4) does not name the dividend upper rate, and Step 3 does not "
        "name the rules for Scottish and Welsh taxpayers). Marriage "
        "Allowance elections stay as made. The payment is not taxable and does not count "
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
            | (tax_reductions(person, period, EXCLUDED_REDUCTIONS) > 0)
        )
        if not may_be_paid.any():
            return nil
        held = {name: person(name, period) for name in CHOICES}
        # The model gives relief at source as a deduction from income, but in
        # law it is not one (s. 192), so it must not use up the income that
        # the net pay contributions would relieve. Both sides of the
        # comparison leave it out.
        other_relief = person("pension_contributions_relief", period) - contributions
        other_relief_present = (may_be_paid & (other_relief > 0)).any()
        gross_gift = person("gift_aid_grossed_up", period)
        # s. 193A(3) Step 3 names s. 192(4) alone, not the provisions for
        # Scottish and Welsh taxpayers (s. 192(4A) and (4B)).
        named = ~person("pays_scottish_income_tax", period) & ~uses_welsh_income_tax(
            person, period
        )
        with household_subset(
            person.simulation, "low_earners_pension_payment", may_be_paid
        ) as homes:
            held = {name: homes.take(value) for name, value in held.items()}

            def outcomes(relief, output, **changes):
                """``output`` with only ``relief`` for pension contributions."""
                inputs = {**held, "pension_contributions_relief": homes.take(relief)}
                if not relief.any():
                    inputs["employee_pension_contributions"] = homes.take(nil)
                inputs.update({k: homes.take(v) for k, v in changes.items()})
                values = person_variable_with_inputs(
                    homes.simulation, period, inputs, output
                )
                return [homes.expand(value) for value in values]

            before = outcomes(nil, tax_measures)
            after = (
                outcomes(contributions, tax_measures)
                if other_relief_present
                else tax_measures(person, period)
            )
            tax_saved = max_(before[0] - after[0], before[1] - after[1])
            # Step 3: relief at source would raise the rate limits by the
            # contributions (s. 192(4)) for someone with income taxed at the
            # higher or additional rate. Gift Aid raises the same limits, so
            # add the contributions to it, with the Personal Allowance held.
            basic_rate_limit = parameters(
                period
            ).gov.hmrc.income_tax.rates.uk.thresholds[1]
            if (may_be_paid & named).any():
                income, allowance, tax = outcomes(nil, higher_rate_position)
                extends = may_be_paid & named & (income > basic_rate_limit + gross_gift)
                if extends.any():
                    _, _, tax_extended = outcomes(
                        nil,
                        higher_rate_position,
                        gift_aid_grossed_up=gross_gift + contributions * extends,
                        personal_allowance=allowance,
                    )
                    relief_at_source = relief_at_source + where(
                        extends, max_(0, tax - tax_extended), 0
                    )
        # Whole pence, so float32 rounding in the two taxes is not paid out.
        payment = max_(0, relief_at_source - max_(0, tax_saved))
        return np.round(where(may_be_paid, payment, 0), 2)
