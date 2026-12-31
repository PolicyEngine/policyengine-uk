from policyengine_uk.model_api import *
from policyengine_uk.utils.income_tax import net_income_from_adjusted_net_income
from policyengine_uk.utils.single_precision import (
    exact_amount_if_unique,
    exact_difference,
    source_total,
)
from policyengine_uk.utils.supplied_inputs import (
    is_supplied_input,
    redefines,
    supplied_input,
)
from policyengine_uk.variables.gov.hmrc.income_tax.bases.taxable_employment_income import (
    taxable_earnings,
    taxable_employment_income,
)
from policyengine_uk.variables.gov.hmrc.income_tax.reliefs.net_income_before_trade_loss_relief import (
    income_before_trade_loss_relief,
    net_income_before_trade_loss_relief,
)


class net_income(Variable):
    value_type = float
    entity = Person
    label = "Income before allowances and Gift Aid adjustments"
    documentation = (
        "The model's taxable income components after trade loss relief "
        "against general income and before pension relief, personal "
        "allowances and the Gift Aid adjustment to adjusted net income. "
        "Pension relief is deducted through allowances. Gift Aid extends rate limits and reduces "
        "adjusted net income, but does not reduce the income charged to tax. "
        "If you override this amount for anyone, enter it for everyone for that year. "
        "An omitted entry or an explicit zero gives no low earner’s pension "
        "payment when any income is left after the contributions."
    )
    definition_period = YEAR
    reference = dict(
        title="Income Tax Act 2007, ss. 23 and 58",
        href="https://www.legislation.gov.uk/ukpga/2007/3/section/58",
    )
    unit = GBP

    def formula(person, period, parameters):
        # An explicitly supplied ANI already includes the s.58 adjustment.
        # Restore Gift Aid and pension relief for the pre-allowance base.
        # Ordinary cases compute the base directly to avoid subtracting and
        # re-adding relief through a float32 ANI cache.
        supplied_ani = supplied_input(person, "adjusted_net_income", period)
        if supplied_ani is not None:
            return net_income_from_adjusted_net_income(person, period, supplied_ani)
        # ITA 2007 ss.23 and 64 deduct trade loss relief at Step 2, before
        # personal allowances, Gift Aid's ANI adjustment and tax rate limits.
        return max_(
            0,
            exact_difference(
                person("net_income_before_trade_loss_relief", period),
                person("trade_loss_relief_against_general_income", period),
            ),
        )


def net_income_for_rate_test(person, period, parameters):
    """Read the source sums before the float32 caches round them twice."""

    def entered_or_reformed(variable):
        name = variable.__name__
        return is_supplied_input(
            person, name, period, person(name, period)
        ) or redefines(person, variable, period)

    stored = person("net_income", period)
    if (
        entered_or_reformed(net_income)
        or supplied_input(person, "adjusted_net_income", period) is not None
    ):
        return exact_amount_if_unique(stored)

    loss = exact_amount_if_unique(
        person("trade_loss_relief_against_general_income", period)
    )
    before = person("net_income_before_trade_loss_relief", period)
    total = exact_amount_if_unique(before)
    if not entered_or_reformed(net_income_before_trade_loss_relief):
        calculated = income_before_trade_loss_relief(person, period, parameters)
        # The component sum already restores unambiguous pennies. Replace
        # the earnings term where pay plus benefits lost a penny in storage.
        components = parameters(
            period
        ).gov.hmrc.income_tax.adjusted_net_income_components
        if "taxable_employment_income" in components and not entered_or_reformed(
            taxable_employment_income
        ):
            earnings = person("taxable_employment_income", period)
            pay = taxable_earnings(person, period)
            calculated = calculated + (
                source_total(earnings, pay, pay) - exact_amount_if_unique(earnings)
            )
        # A reported State Pension split in float32 can leave its parts a step
        # off the penny. Bring the sum back, or it passes a limit it equals.
        # Not beside a loss with a fraction of a penny: the income can have
        # the same fraction, and the two cancel. A split State Pension keeps
        # its step there (#4075).
        whole = np.round(calculated, 2)
        near = np.abs(calculated - whole) <= 0.002
        near &= np.abs(loss - np.round(loss, 2)) < 0.000_001
        calculated = where(near, whole, calculated)
        total = source_total(before, calculated, calculated)
    return source_total(stored, max_(0, total - loss), total)
