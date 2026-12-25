from policyengine_uk.model_api import *
from policyengine_uk.utils.income_tax import income_tax_base
from policyengine_uk.utils.income_tax_reductions import add_step_6_reductions


class gift_aid_charge(Variable):
    value_type = float
    entity = Person
    label = "Income Tax on Gift Aid donations that the donor's tax does not cover"
    documentation = (
        "A Gift Aid gift is treated as made after basic rate tax, which the "
        "charity reclaims (ITA 2007 s. 414(2)(a)). Where that tax is more than "
        "the donor's income tax and capital gains tax, the donor loses the "
        "personal, blind person's and married couple's allowances as far as "
        "needed to make them equal (s. 423), and any difference left is "
        "charged as income tax (s. 424). Together these bring the two taxes up "
        "to the tax treated as deducted, so this variable holds the whole "
        "difference and leaves the allowances as they are. Income tax here is "
        "the Step 5 tax less the Step 6 reductions, without Step 7 charges "
        "(s. 425). Section 425(4) ignores the reductions for maintenance and "
        "foreign tax, and s. 29(4A) stops the investment reductions from taking "
        "tax below the tax treated as deducted. other_tax_credits holds all of "
        "these together, so the charge ignores it. The model takes personal "
        "pension contributions off income in place of the tax relief given at "
        "source (FA 2004 s. 192), which is no deduction from the donor's tax, "
        "so the formula adds that relief back at the basic rate. income_tax "
        "adds the charge outside the tax that means tests deduct: like the "
        "winter fuel payment charge, it recovers a payment and is not tax on "
        "the income they count. The Marriage Allowance election and the "
        "property allowance election are weighed before it."
    )
    definition_period = YEAR
    unit = GBP
    reference = [
        dict(
            title="Income Tax Act 2007 s. 414",
            href="https://www.legislation.gov.uk/ukpga/2007/3/section/414",
        ),
        dict(
            title="Income Tax Act 2007 s. 423",
            href="https://www.legislation.gov.uk/ukpga/2007/3/section/423",
        ),
        dict(
            title="Income Tax Act 2007 s. 424",
            href="https://www.legislation.gov.uk/ukpga/2007/3/section/424",
        ),
        dict(
            title="Income Tax Act 2007 s. 425",
            href="https://www.legislation.gov.uk/ukpga/2007/3/section/425",
        ),
    ]

    def formula(person, period, parameters):
        income_tax = parameters(period).gov.hmrc.income_tax
        basic_rate = income_tax.rates.uk.rates[0]
        treated_as_deducted = basic_rate * max_(
            0, person("gift_aid_grossed_up", period)
        )
        if not (treated_as_deducted > 0).any():
            return person.empty_array()
        step_6 = [
            name
            for name in income_tax.step_6_tax_reductions
            if name != "other_tax_credits"
        ]
        reductions = add_step_6_reductions(person, period, step_6) if step_6 else 0
        tax = max_(0, person("income_tax_pre_charges", period) - max_(0, reductions))
        # Relief at source, on the part of the contribution that the model
        # took off taxable income.
        contribution = max_(
            0,
            min_(
                person("personal_pension_contributions", period),
                person("pension_contributions_relief", period),
            ),
        )
        taxable_income = max_(
            0,
            income_tax_base(person, "net_income", period)
            - income_tax_base(person, "allowances", period)
            + contribution,
        )
        tax = tax + basic_rate * min_(contribution, taxable_income)
        uncovered = max_(0, treated_as_deducted - tax)
        if not (uncovered > 0).any():
            return uncovered
        return max_(0, uncovered - person("capital_gains_tax", period))
