from policyengine_uk.model_api import *


class firm_bid_levy_england_wales_paid(Variable):
    value_type = float
    entity = Firm
    label = "Business improvement district levy (England and Wales)"
    documentation = (
        "An amount supplied by the firm, not a computed rule: the business "
        "improvement district levies the firm paid as a ratepayer in "
        "England and Wales (Local Government Act 2003 Part 4). Each BID "
        "proposal approved by ballot sets its own rate, usually 1% to 4% of "
        "rateable value, for up to five years. Not the property owner BID "
        "levy. A term of firm_statutory_levies through the fee table. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.gov.uk/business-improvement-districts"


class firm_bid_levy_scotland_paid(Variable):
    value_type = float
    entity = Firm
    label = "Business improvement district levy (Scotland)"
    documentation = (
        "An amount supplied by the firm, not a computed rule: the business "
        "improvement district levies the firm paid in Scotland (Planning "
        "etc. (Scotland) Act 2006 Part 9). Each BID proposal approved by "
        "ballot sets its own levy; there is no national rate or cap. A term "
        "of firm_statutory_levies through the fee table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/ssi/2007/202/contents/made"


class firm_bid_levy_northern_ireland_paid(Variable):
    value_type = float
    entity = Firm
    label = "Business improvement district levy (Northern Ireland)"
    documentation = (
        "An amount supplied by the firm, not a computed rule: the business "
        "improvement district levies the firm paid as an eligible ratepayer "
        "in Northern Ireland (Business Improvement Districts Act (Northern "
        "Ireland) 2013 ss1, 12). Each BID proposal approved by ballot sets "
        "its own levy; there is no national rate or cap. A term of "
        "firm_statutory_levies through the fee table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/nia/2013/5/section/12"
