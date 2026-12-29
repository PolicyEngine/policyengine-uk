from policyengine_uk.model_api import *
from policyengine_uk.utils.statutory_parental_pay import weeks_worked_out


class tax_credits_statutory_parental_pay(Variable):
    value_type = float
    entity = Person
    label = "Statutory maternity and paternity pay counted for tax credits"
    documentation = (
        "The amount by which statutory maternity pay and statutory paternity "
        "pay each exceed £100 a week, over the weeks they were paid. Pay "
        "worked out from facts (statutory_maternity_pay_received) uses the "
        "weeks entered with them. Where "
        "no weeks are given, it assumes that every week was at the flat "
        "rate, up to the most weeks one birth allows. That counts too much "
        "pay where the weekly amount was below the flat rate: about £1,550 "
        "for 39 weeks at £110.70 in 2024-25. It counts too little where only "
        "some of the leave falls in the year and includes the first six weeks "
        "at 90% of earnings: about £1,160 for six weeks at £540. The model "
        "holds a year's pay, so it compares the average week with £100. It "
        "has no adoption, shared parental or parental bereavement pay, which "
        "the regulation treats the same way."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2002/2006/regulation/4"

    def formula(person, period, parameters):
        p = parameters(period).gov.dwp.tax_credits.means_test.statutory_parental_pay
        counted = 0
        for payment, most_weeks in [
            ("statutory_maternity_pay", p.maximum_weeks.maternity),
            ("statutory_paternity_pay", p.maximum_weeks.paternity),
        ]:
            pay = max_(person(f"{payment}_received", period), 0)
            given = person(f"{payment}_weeks", period)
            # A reform could set the flat rate to nil.
            estimated = min_(pay / max_(p.weekly_rate, 0.01), most_weeks)
            # Pay worked out from facts comes with its own weeks.
            worked_out = weeks_worked_out(person, payment, period, parameters)
            weeks = select(
                [worked_out >= 0, given >= 0], [worked_out, given], default=estimated
            )
            counted += max_(pay - weeks * p.weekly_disregard, 0)
        return counted
