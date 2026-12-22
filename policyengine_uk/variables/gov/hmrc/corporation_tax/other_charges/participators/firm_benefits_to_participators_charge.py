from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_benefits_to_participators_charge(Variable):
    value_type = float
    entity = Firm
    label = "Firm tax on benefits conferred on participators"
    documentation = (
        "Tax due from a close company under CTA 2010 section 464A, as if it "
        "were corporation tax, on the value of benefits conferred on a "
        "participator or an associate under tax avoidance arrangements "
        "(firm_benefits_to_participators), at the dividend upper rate for "
        "the tax year the benefit is conferred (Income Tax Act 2007 section "
        "8(2)). The model takes benefits conferred in a year to be "
        "conferred in that tax year. The tax is outside the profit "
        "computation and outside corporation_tax."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "firm_liable_to_corporation_tax"
    reference = (
        "https://www.legislation.gov.uk/ukpga/2010/4/section/464A",
        "https://www.legislation.gov.uk/ukpga/2007/3/section/8",
    )

    def formula(firm, period, parameters):
        dividend_upper_rate = parameters(
            period
        ).gov.hmrc.income_tax.rates.dividends.rates[1]
        return dividend_upper_rate * firm("firm_benefits_to_participators", period)
