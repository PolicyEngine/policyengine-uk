from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_loans_to_participators_charge(Variable):
    value_type = float
    entity = Firm
    label = "Firm tax on loans to participators"
    documentation = (
        "Tax due from a close company under CTA 2010 section 455, as if it "
        "were corporation tax, on loans and advances to participators still "
        "outstanding when the tax falls due (firm_loans_to_participators), "
        "at the dividend upper rate for the tax year the loan is made: "
        "33.75% from 2022-23 to 2025-26 and 35.75% from 2026-27 (Income "
        "Tax Act 2007 section 8(2), as amended by Finance Act 2026 section "
        "4). Before 6 April 2016 the rate was a fixed 25% (Finance Act 2016 "
        "section 50). The model takes loans made in a year to be made in the "
        "tax year starting that April: a loan made on 1 to 5 April falls in "
        "the earlier tax year in law but is charged here at the new rate, "
        "which matters only in a year the rate changes (2016, 2022 and "
        "2026). Less the section 458 relief due in the year "
        "for loans charged earlier and repaid, released or written off "
        "after the tax fell due (firm_loans_to_participators_relief, an "
        "amount supplied), so the result can be negative in a year when "
        "that relief exceeds the new charge. A negative loan or relief counts "
        "as 0. Not modelled: the section 456 "
        "exceptions and the section 464A charge, which is "
        "firm_benefits_to_participators_charge. The tax is outside the "
        "profit computation and outside corporation_tax."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "firm_liable_to_corporation_tax"
    reference = (
        "https://www.legislation.gov.uk/ukpga/2010/4/section/455",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/458",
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
        loans = max_(firm("firm_loans_to_participators", period), 0)
        relief = max_(firm("firm_loans_to_participators_relief", period), 0)
        return rate * loans - relief
