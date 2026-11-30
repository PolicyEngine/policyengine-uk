from policyengine_uk.model_api import *


class pension_annual_allowance_chargeable_amount(Variable):
    value_type = float
    entity = Person
    label = "Chargeable amount for the pension annual allowance charge"
    documentation = (
        "The default chargeable amount (FA 2004 s. 227ZA(3)): the total pension "
        "input amount less the annual allowance, which unused annual allowance "
        "brought forward increases (s. 228A(2)). Nil if the input amount is "
        "within that allowance. For an existing scheme member in 2015–16, "
        "supply the statutory pre-alignment pension input to apply the two "
        "standard allowance periods under s. 228C."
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
    ]
    unit = GBP

    def formula(person, period, parameters):
        pension_input_amount = person(
            "pension_contributions_for_annual_allowance", period
        )
        earlier_unused = max_(0, person("unused_pension_annual_allowance", period))
        annual_allowance = person("pension_annual_allowance", period)
        standard_chargeable = max_(
            0, pension_input_amount - (annual_allowance + earlier_unused)
        )
        if period.start.year != 2015:
            return standard_chargeable

        pre_input_given = person("pension_input_pre_alignment", period)
        pre_input = clip(pre_input_given, 0, max_(0, pension_input_amount))
        post_input = max_(0, pension_input_amount - pre_input)
        allowance = parameters(period).gov.hmrc.income_tax.allowances.annual_allowance
        pre_excess = max_(0, pre_input - allowance.pre_alignment_limit)
        pre_chargeable = max_(0, pre_excess - earlier_unused)
        earlier_unused_for_post = max_(0, earlier_unused - pre_excess)
        carried_from_pre = clip(
            allowance.pre_alignment_limit - pre_input,
            0,
            allowance.pre_alignment_carry_forward_cap,
        )
        post_chargeable = max_(
            0, post_input - carried_from_pre - earlier_unused_for_post
        )
        return where(
            pre_input_given >= 0,
            pre_chargeable + post_chargeable,
            standard_chargeable,
        )
