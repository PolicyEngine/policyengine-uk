from policyengine_uk.model_api import *


def split_year_chargeable_amount(
    pension_input_amount, first_share, brought_forward, allowance, multiple
):
    """The 2015-16 chargeable amount (FA 2004 s. 228C(2)-(6)).

    ``allowance`` is the standard annual allowance, £40,000 in law. The law
    allows twice that (``multiple``) in the first part, and lets at most one
    standard allowance carry over from it.
    Someone who joined a scheme after 8 July 2015 keeps the standard £40,000
    for the second part, which equals the most that others can carry over.
    """
    first_input = pension_input_amount * first_share
    second_input = pension_input_amount - first_input
    first_allowance = allowance * multiple
    first_excess = max_(0, first_input - first_allowance)
    brought_forward_used = min_(first_excess, brought_forward)
    carried_over = min_(
        max_(0, first_allowance - max_(0, first_input)),
        allowance,
    )
    second_excess = max_(
        0, second_input - carried_over - (brought_forward - brought_forward_used)
    )
    return first_excess - brought_forward_used + second_excess


class pension_annual_allowance_chargeable_amount(Variable):
    value_type = float
    entity = Person
    label = "Chargeable amount for the pension annual allowance charge"
    documentation = (
        "The default chargeable amount (FA 2004 s. 227ZA(3)): the total pension "
        "input amount less the annual allowance, which unused annual allowance "
        "brought forward increases (s. 228A(2)). Nil if the input amount is "
        "within that allowance. In 2015-16 it is the sum of the chargeable "
        "amounts for two parts of the year (s. 228C): input to 8 July 2015 "
        "over £80,000, and input from 9 July 2015 over what was left of that, "
        "up to £40,000. Allowance brought forward from earlier years covers "
        "the first part before the second. The whole year is one input in "
        "the model, split by pension_input_share_before_9_july_2015."
    )
    definition_period = YEAR
    reference = [
        dict(
            title="Finance Act 2004 s. 227ZA",
            href="https://www.legislation.gov.uk/ukpga/2004/12/section/227ZA",
        ),
        dict(
            title="Finance Act 2004 s. 228A",
            href="https://www.legislation.gov.uk/ukpga/2004/12/section/228A",
        ),
        dict(
            title="Finance Act 2004 s. 228C (2015-16)",
            href="https://www.legislation.gov.uk/ukpga/2004/12/section/228C",
        ),
    ]
    unit = GBP

    def formula(person, period, parameters):
        pension_input_amount = person(
            "pension_contributions_for_annual_allowance", period
        )
        brought_forward = max_(0, person("unused_pension_annual_allowance", period))
        if period.start.year == 2015:
            return split_year_chargeable_amount(
                pension_input_amount,
                clip(person("pension_input_share_before_9_july_2015", period), 0, 1),
                brought_forward,
                person("pension_annual_allowance", period),
                parameters(
                    period
                ).gov.hmrc.income_tax.allowances.annual_allowance.pre_alignment_multiple,
            )
        annual_allowance = person("pension_annual_allowance", period) + brought_forward
        return max_(0, pension_input_amount - annual_allowance)
