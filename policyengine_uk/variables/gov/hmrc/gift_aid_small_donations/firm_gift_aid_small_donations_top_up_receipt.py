from policyengine_uk.model_api import *


class firm_gift_aid_small_donations_top_up_receipt(Variable):
    value_type = float
    entity = Firm
    label = "Gift Aid Small Donations Scheme top-up received"
    documentation = (
        "The top-up the firm received in the year under the Gift Aid Small "
        "Donations Scheme: BR / (1 - BR) times the least of "
        "firm_small_donations_received, the donations limit (£8,000 from 6 "
        "April 2016, £5,000 from 6 April 2013) and 10 times "
        "firm_gift_aid_donations_received, where BR is the UK basic rate. "
        "HMRC treats it as public spending, not a tax relief. Not modelled: "
        "the extra limit for community buildings (the result is a lower "
        "bound there), the shared limit of connected charities (an upper "
        "bound there) and the bar after a Gift Aid penalty. Exchequer "
        "support: a term of firm_exchequer_support_received. It is not "
        "netted off any tax."
    )
    definition_period = YEAR
    unit = GBP
    reference = [
        "https://www.gov.uk/government/publications/charities-detailed-guidance-notes/chapter-8-the-gift-aid-small-donations-scheme-from-6-april-2017",
        "https://www.legislation.gov.uk/ukpga/2012/23/section/1",
    ]

    def formula(firm, period, parameters):
        basic_rate = parameters(period).gov.hmrc.income_tax.rates.uk.rates[0]
        p = parameters(period).gov.hmrc.gift_aid_small_donations
        small = max_(firm("firm_small_donations_received", period), 0)
        gift_aid = max_(firm("firm_gift_aid_donations_received", period), 0)
        eligible = min_(min_(small, p.donations_limit), p.matching_multiple * gift_aid)
        return eligible * basic_rate / (1 - basic_rate)
