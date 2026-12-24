from policyengine_uk.model_api import *


class tax_credits_statutory_parental_pay(Variable):
    value_type = float
    entity = Person
    label = "Statutory maternity and paternity pay counted for tax credits"
    documentation = (
        "The amount by which statutory maternity pay and statutory paternity "
        "pay each exceed £100 a week, over the weeks they were paid. The model "
        "holds a year's pay, so it compares the average week with £100: weeks "
        "paid below £100 reduce the amount counted, where the law would count "
        "them as nil. The model has no adoption, shared parental or parental "
        "bereavement pay, which the regulation treats the same way."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2002/2006/regulation/4"

    def formula(person, period, parameters):
        p = parameters(period).gov.dwp.tax_credits.means_test.statutory_parental_pay
        counted = 0
        for payment in ["statutory_maternity_pay", "statutory_paternity_pay"]:
            weeks = max_(person(f"{payment}_weeks", period), 0)
            counted += max_(person(payment, period) - weeks * p.weekly_disregard, 0)
        return counted
