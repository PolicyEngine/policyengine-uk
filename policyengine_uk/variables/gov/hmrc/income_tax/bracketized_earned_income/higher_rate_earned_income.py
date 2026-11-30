from policyengine_uk.model_api import *


class higher_rate_earned_income(Variable):
    value_type = float
    entity = Person
    label = "Earned taxable income in the UK higher-rate band"
    documentation = (
        "Uses the main UK thresholds for this intermediate amount. The "
        "earned_income_tax formula uses the applicable rate schedule for liability."
    )
    definition_period = YEAR
    unit = GBP
    reference = dict(
        title="Income Tax Act 2007, s. 10",
        href="https://www.legislation.gov.uk/ukpga/2007/3/section/10",
    )

    def formula(person, period, parameters):
        income = person("earned_taxable_income", period)
        thresholds = parameters(period).gov.hmrc.income_tax.rates.uk.thresholds
        # ITA 2007 s.414(2)(b): extend both UK rate limits by the gross gift.
        gross_gift = person("gift_aid_grossed_up", period)
        return clip(
            income, (thresholds[1] + gross_gift), (thresholds[2] + gross_gift)
        ) - (thresholds[1] + gross_gift)
