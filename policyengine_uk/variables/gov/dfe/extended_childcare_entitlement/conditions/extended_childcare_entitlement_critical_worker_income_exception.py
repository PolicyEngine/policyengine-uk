from policyengine_uk.model_api import *
from policyengine_uk.utils.childcare import term_parameter_instants
from policyengine_uk.utils.childcare import critical_worker_income


class extended_childcare_entitlement_critical_worker_income_exception(Variable):
    value_type = bool
    entity = Person
    label = "over the working parent hours income limit only through critical work"
    documentation = (
        "Whether this person's adjusted net income is over the ordinary "
        "£100,000 limit but allowed: in 2020-21, a critical worker with no "
        "more than £150,000, whose income over £100,000 is mainly, read as "
        "more than half, from work because of coronavirus "
        "(coronavirus_critical_worker_extra_income). It began on 31 July "
        "2020, so it gives hours from the term starting in September 2020."
    )
    definition_period = YEAR
    reference = "https://www.legislation.gov.uk/uksi/2016/1257/regulation/4/2021-04-05"

    def formula(person, period, parameters):
        limit = parameters(period).gov.dfe.extended_childcare_entitlement.income.limit
        critical_worker_limit = max(
            parameters(
                instant
            ).gov.dfe.extended_childcare_entitlement.income.critical_worker_limit
            for instant in term_parameter_instants(period.start.year)
        )
        income, extra = critical_worker_income(person, period, parameters)
        excess = income - limit * 100
        return (
            (excess > 0)
            & (income <= critical_worker_limit * 100)
            & (excess < 2 * extra)
        )
