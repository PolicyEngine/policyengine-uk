from policyengine_uk.model_api import *


class firm_reservist_cost_award_receipt(Variable):
    value_type = float
    entity = Firm
    label = "Reservist employer cost awards received"
    documentation = (
        "An amount supplied, not a computed rule: awards the firm received "
        "in the year from the Ministry of Defence for the extra cost of "
        "replacing a mobilised reservist employee: replacement cost above "
        "the reservist's own earnings (up to £110 a day from 14 April "
        "2005), training for the replacement (up to £2,000 from 27 March "
        "2015) and clothing (75% of the cost, up to £300, from 27 March "
        "2015). Each award repays the firm's own cost up to a cap, so the "
        "firm supplies the amount; the caps are not coded. The £500 a month "
        "payment to small employers is firm_reservist_sme_payment_receipt. "
        "Exchequer support: a term of firm_exchequer_support_received. It "
        "is not netted off any tax. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.gov.uk/employee-reservist/financial-support-for-employers"
