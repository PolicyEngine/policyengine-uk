from policyengine_uk.model_api import *
from policyengine_uk.utils.tariff_income import tariff_steps


def deemed_income_from_capital(capital, policy):
    excess = max_(0, capital - policy.lower_threshold)
    steps = tariff_steps(excess, policy.tariff_income.step)
    return steps * policy.tariff_income.amount * WEEKS_IN_YEAR


class pension_credit_deemed_income(Variable):
    label = "Pension Credit deemed income from capital"
    entity = BenUnit
    definition_period = YEAR
    value_type = float
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2002/1792/regulation/15"

    def formula(benunit, period, parameters):
        p = parameters(period).gov.dwp.pension_credit.income.capital
        capital = benunit("pension_credit_assessable_capital", period)
        return deemed_income_from_capital(capital, p)
