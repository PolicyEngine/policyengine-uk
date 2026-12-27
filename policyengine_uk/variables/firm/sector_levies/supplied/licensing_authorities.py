from policyengine_uk.model_api import *


class firm_licensing_act_premises_fees_other_paid(Variable):
    value_type = float
    entity = Firm
    label = "Licensing Act 2003 premises fees not computed by a row"
    documentation = (
        "An amount supplied by the firm, not a computed rule: Licensing Act "
        "2003 premises fees other than the application and annual fee rows "
        "by rateable value band of gov.fees.licensing_authorities: the "
        "additional application and annual fees for premises with a "
        "capacity of 5,000 or more (SI 2005/79 Schedules 3 and 5 Part 2, "
        "from £500 a year at 5,000 to 9,999 rising to £32,000 at 90,000 or "
        "more) and the smaller fees for minor variations, transfers and "
        "similar notices. A term of firm_statutory_fees through the fee "
        "table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2005/79/schedule/2"


class firm_gambling_premises_licence_fees_paid(Variable):
    value_type = float
    entity = Firm
    label = "Gambling premises licence fees (England and Wales)"
    documentation = (
        "An amount supplied by the firm, not a computed rule: gambling "
        "premises licence fees the firm pays a licensing authority in "
        "England or Wales, set by the authority to cost up to national "
        "maxima (SI 2007/479 Schedule): maximum annual fees of £15,000 for "
        "a regional casino, £10,000 large casino, £5,000 small casino, "
        "£3,000 converted casino, £1,000 bingo, adult gaming centre or "
        "track betting, £750 family entertainment centre and £600 other "
        "betting premises, with maxima also for new applications, "
        "variations, transfers, reinstatements and provisional statements. "
        "A term of firm_statutory_fees through the fee table. Defaults to "
        "0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2007/479/schedule/made"
