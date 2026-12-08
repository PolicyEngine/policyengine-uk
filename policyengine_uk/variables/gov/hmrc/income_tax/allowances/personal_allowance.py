from policyengine_uk.model_api import *
from policyengine_uk.utils.income_tax import statutory_marriage_allowance_value


def personal_allowance_before_election(person, period, parameters):
    """The tapered s. 35 allowance, before any transfer."""
    PA = parameters(period).gov.hmrc.income_tax.allowances.personal_allowance
    ANI = person("adjusted_net_income", period)
    # adjusted_net_income includes the s.58 Gift Aid and pension relief.
    excess = max_(0, ANI - PA.maximum_ANI)
    reduction = excess * PA.reduction_rate
    return max_(0, np.ceil(PA.amount - reduction))


class personal_allowance(Variable):
    value_type = float
    entity = Person
    label = "Personal Allowance for the year"
    unit = GBP
    definition_period = YEAR
    reference = [
        dict(
            title="Income Tax Act 2007 s. 35, s. 58",
            href="https://www.legislation.gov.uk/ukpga/2007/3/section/35",
        ),
        dict(
            title="Income Tax Act 2007 s. 55B(6)",
            href="https://www.legislation.gov.uk/ukpga/2007/3/section/55B",
        ),
    ]

    def formula(person, period, parameters):
        allowance = personal_allowance_before_election(person, period, parameters)
        # A Marriage Allowance election cuts the electing spouse's allowance
        # by the transferable amount (s. 55B(6)).
        relinquished = statutory_marriage_allowance_value(
            person, "marriage_allowance_relinquished", period
        )
        return max_(0, allowance - relinquished)
