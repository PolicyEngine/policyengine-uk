from policyengine_uk.model_api import *


class pension_annual_allowance_chargeable_amount(Variable):
    value_type = float
    entity = Person
    label = "Chargeable amount for the pension annual allowance charge"
    documentation = (
        "The default chargeable amount (FA 2004 s. 227ZA(3)): the total pension "
        "input amount less the annual allowance, which unused annual allowance "
        "brought forward increases (s. 228A(2)). Nil if the input amount is "
        "within that allowance. For someone who has flexibly accessed a pension "
        "and whose money purchase input is over the money purchase annual "
        "allowance, it is the alternative chargeable amount if that is larger "
        "(ss. 227ZA(1) and 227B): the money purchase input over that limit, "
        "plus the defined-benefit input over the rest of the annual allowance. "
        "Unused allowance brought forward can only cover the defined-benefit "
        "part. Hybrid arrangements (s. 227D) are not modelled."
    )
    definition_period = YEAR
    reference = [
        dict(
            title="Finance Act 2004 s. 227ZA",
            href="https://www.legislation.gov.uk/ukpga/2004/12/section/227ZA",
        ),
        dict(
            title="Finance Act 2004 s. 227B",
            href="https://www.legislation.gov.uk/ukpga/2004/12/section/227B",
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
        annual_allowance = person("pension_annual_allowance", period) + max_(
            0, person("unused_pension_annual_allowance", period)
        )
        default_amount = max_(0, pension_input_amount - annual_allowance)

        has_flexible_access = person("has_flexibly_accessed_pension", period)
        limit = parameters(
            period
        ).gov.hmrc.income_tax.allowances.annual_allowance.money_purchase
        if np.isinf(limit) or not has_flexible_access.any():
            return default_amount
        # s. 227ZA(1)(b)-(c) and s. 227B. A supplied total input amount may be
        # below the defined-benefit amount; none of it is then money purchase.
        defined_benefit_input = min_(
            max_(0, person("defined_benefit_pension_input_amount", period)),
            max_(0, pension_input_amount),
        )
        money_purchase_input = pension_input_amount - defined_benefit_input
        alternative_allowance = max_(0, annual_allowance - limit)
        alternative_amount = max_(0, money_purchase_input - limit) + max_(
            0, defined_benefit_input - alternative_allowance
        )
        return where(
            has_flexible_access & (money_purchase_input > limit),
            max_(default_amount, alternative_amount),
            default_amount,
        )
