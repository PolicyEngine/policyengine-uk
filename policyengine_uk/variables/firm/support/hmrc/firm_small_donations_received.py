from policyengine_uk.model_api import *


class firm_small_donations_received(Variable):
    value_type = float
    entity = Firm
    label = "Small donations received"
    documentation = (
        "Cash gifts, and contactless gifts from 16 January 2017, of £30 or "
        "less each (£20 or less before 6 April 2019) that the firm "
        "collected in the UK in the year with no Gift Aid declaration, as "
        "defined for the Gift Aid Small Donations Scheme. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.gov.uk/government/publications/charities-detailed-guidance-notes/chapter-8-the-gift-aid-small-donations-scheme-from-6-april-2017"
