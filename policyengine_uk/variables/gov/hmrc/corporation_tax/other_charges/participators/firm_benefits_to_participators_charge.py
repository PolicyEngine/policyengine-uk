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
        "8(2)). Before 6 April 2016 the rate was a fixed 25% (Finance Act "
        "2016 section 50). The model takes benefits conferred in a year to be "
        "conferred in the tax year starting that April: a benefit conferred "
        "on 1 to 5 April falls in the earlier tax year in law but is charged "
        "here at the new rate, which matters only in a year the rate changes "
        "(2016, 2022 and 2026). A negative benefit counts as nil. Not "
        "modelled: the relief for return payments to the company made before "
        "30 October 2024 (section 464B, omitted by Finance Act 2025 section "
        "81). The tax is outside the profit "
        "computation and outside corporation_tax."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "firm_liable_to_corporation_tax"
    reference = (
        "https://www.legislation.gov.uk/ukpga/2010/4/section/464A",
        "https://www.legislation.gov.uk/ukpga/2007/3/section/8",
        "https://www.legislation.gov.uk/ukpga/2016/24/section/50/enacted",
    )

    def formula(firm, period, parameters):
        p = parameters(period).gov.hmrc
        participators = p.corporation_tax.other_charges.participators
        rate = (
            p.income_tax.rates.dividends.rates[1]
            if participators.follows_dividend_upper_rate
            else participators.fixed_rate
        )
        return rate * max_(firm("firm_benefits_to_participators", period), 0)
