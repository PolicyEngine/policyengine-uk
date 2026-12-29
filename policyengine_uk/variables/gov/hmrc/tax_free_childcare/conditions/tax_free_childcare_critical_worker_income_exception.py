from policyengine_uk.model_api import *
from policyengine_uk.utils.childcare import critical_worker_income


class tax_free_childcare_critical_worker_income_exception(Variable):
    value_type = bool
    entity = Person
    label = "over the Tax-Free Childcare income limit only through critical work"
    documentation = (
        "Whether this person's adjusted net income is over the ordinary "
        "£100,000 limit but allowed: in 2020-21, a critical worker with no "
        "more than £150,000, who would have had no more than £100,000 without "
        "the extra income coronavirus brought "
        "(coronavirus_critical_worker_extra_income). The excess is then all "
        "from that work, which meets reg 15(1B)."
    )
    definition_period = YEAR
    reference = "https://www.legislation.gov.uk/uksi/2015/448/regulation/15/2021-04-05"

    def formula(person, period, parameters):
        p = parameters(period).gov.hmrc.tax_free_childcare.income
        income, extra = critical_worker_income(person, period, parameters)
        excess = income - p.income_limit * 100
        return (
            (excess > 0)
            & (income <= p.critical_worker_income_limit * 100)
            & (excess <= extra)
        )
