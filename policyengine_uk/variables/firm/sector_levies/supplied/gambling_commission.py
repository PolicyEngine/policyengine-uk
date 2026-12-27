from policyengine_uk.model_api import *


class firm_gambling_commission_fees_other_paid(Variable):
    value_type = float
    entity = Firm
    label = "Gambling Commission fees not computed by a row"
    documentation = (
        "An amount supplied by the firm, not a computed rule: Gambling "
        "Commission operating and personal licence fees other than the "
        "remote casino, bingo and virtual event betting annual fee rows of "
        "gov.fees.gambling_commission: other licence types (remote general "
        "betting, general betting limited, society lotteries and the rest "
        "of Annex One), application fees (Annex Two), the 75% first annual "
        "fee, and fees under the 2017 Regulations before 1 October 2026. A "
        "term of firm_statutory_fees through the fee table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2026/828/made"


class firm_gc_remote_casino_bingo_licence_ggy(Variable):
    value_type = float
    entity = Firm
    label = "Gross gambling yield on the firm's remote casino, bingo or virtual betting licence"
    documentation = (
        "The annual gross gambling yield on the firm's remote casino, bingo "
        "or virtual event betting operating licence, which picks the band "
        "of the Gambling Commission's annual fee (Gambling (Operating "
        "Licence and Single-Machine Permit Fees) Regulations 2017 as "
        "amended by SI 2026/828). An input, not a charge: the tier measure "
        "of "
        "gov.fees.gambling_commission.remote_casino_bingo_virtual_betting_annual_fee. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = "currency-GBP"
    reference = "https://www.legislation.gov.uk/uksi/2026/828/made"


class firm_national_lottery_good_causes_paid(Variable):
    value_type = float
    entity = Firm
    label = "National Lottery payments to good causes"
    documentation = (
        "An amount supplied by the firm, not a computed rule: the payments "
        "the National Lottery operator makes to good causes under Condition "
        "15 and Schedule 5 Part B of its section 5 licence: the fixed £75m "
        "a licence year indexed to CPI plus 94.2% of the surplus, or all "
        "the surplus where that is smaller (P = X x I + (1 - F) x S + A, "
        "floored at S), plus unclaimed prizes. One payer; the surplus is "
        "not a quantity the model builds. A term of firm_statutory_levies "
        "through the fee table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.gamblingcommission.gov.uk/public-and-players/guide/licence-to-run-the-national-lottery"
