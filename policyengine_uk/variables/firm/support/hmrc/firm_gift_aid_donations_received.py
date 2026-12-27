from policyengine_uk.model_api import *


class firm_gift_aid_donations_received(Variable):
    value_type = float
    entity = Firm
    label = "Gift Aid donations received"
    documentation = (
        "Donations from individuals, net as received, on which the firm "
        "made a Gift Aid claim in the year as a charity or community "
        "amateur sports club. Gifts from companies, trusts and other "
        "charities are left out. Read by the Gift Aid repayment memo and by "
        "the small donations top-up. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.gov.uk/government/publications/charities-detailed-guidance-notes/chapter-6-claims-and-returns"
