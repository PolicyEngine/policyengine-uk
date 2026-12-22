from policyengine_uk.model_api import *


class firm_gift_aid_repayment_received(Variable):
    value_type = float
    entity = Firm
    label = "Gift Aid repayments received (memo)"
    documentation = (
        "The Gift Aid repayment the firm received in the year on its Gift "
        "Aid donations: firm_gift_aid_donations_received times BR / (1 - "
        "BR), where BR is the UK basic rate of income tax (25p per £1 at "
        "20%). The rate is the UK basic rate even where the donor pays "
        "Scottish income tax. In law the repayment is income tax treated as "
        "paid by the charity (ITA 2007 s.520 for trusts, CTA 2010 s.471 for "
        "companies), and HMRC reports it as a charity tax relief, so it is "
        "a memo in no total: not support, not public service income, not "
        "taken off household income tax and not added to government "
        "spending. Donors' higher rate relief is in the household model "
        "(gift_aid). The repayment follows the tax year of the gift; the "
        "model uses the firm's year. Years before 2015-16, where the model "
        "has no UK income tax rates, give 0."
    )
    definition_period = YEAR
    unit = GBP
    reference = [
        "https://www.gov.uk/government/publications/charities-detailed-guidance-notes/chapter-6-claims-and-returns",
        "https://www.legislation.gov.uk/ukpga/2007/3/section/520",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/471",
    ]

    def formula(firm, period, parameters):
        # The model's UK income tax rates start in 2015-16; earlier years
        # have no basic rate, so they give 0.
        rates = parameters(period).gov.hmrc.income_tax.rates.uk.rates
        basic_rate = rates[0] if len(rates) else 0
        donations = max_(firm("firm_gift_aid_donations_received", period), 0)
        return donations * basic_rate / (1 - basic_rate)
