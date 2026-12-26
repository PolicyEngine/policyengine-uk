from policyengine_uk.model_api import *


class firm_gambling_commission_fees_other_paid(Variable):
    value_type = float
    entity = Firm
    label = "Gambling Commission fees not computed by a row"
    documentation = (
        "An amount supplied by the firm, not a computed rule: Gambling "
        "Commission fees that have no row in "
        "gov.fees.gambling_commission: reduced application fees, change of "
        "control fees, fees to add an activity, first annual fees, remote "
        "platform licences, combined remote licences with their own fee, "
        "personal licences, and fees before 1 October 2026. Do not enter a "
        "fee that a row computes. A term of "
        "firm_statutory_fees through the fee table. Defaults to 0."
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
        "The application_fee_remote_casino_bingo_virtual_betting row reads it "
        "too, as the yield the licence applied for would authorise. "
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


class firm_gc_casino_licence_yield(Variable):
    value_type = float
    entity = Firm
    label = (
        "Annual gross gambling yield on the firm's "
        "non-remote casino (new or existing) licence"
    )
    documentation = (
        "The annual gross gambling yield on the firm's "
        "non-remote casino (new or existing) "
        "operating licence, or that a licence applied for would authorise. It "
        "picks the band of the Gambling Commission's annual fee and application "
        "fee (SI 2017/303 as amended by SI 2026/828). An input, not a charge: "
        "the tier measure of the "
        "annual_fee_casino and "
        "application_fee_casino "
        "rows of gov.fees.gambling_commission. "
        "For an existing casino licence, which covers only premises with a "
        "converted casino premises licence, enter annual gross gaming yield "
        "(regulation 3(2)(b)). "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2026/828/made"


class firm_gc_bingo_licence_yield(Variable):
    value_type = float
    entity = Firm
    label = "Annual gross gambling yield on the firm's non-remote bingo licence"
    documentation = (
        "The annual gross gambling yield on the firm's "
        "non-remote bingo "
        "operating licence, or that a licence applied for would authorise. It "
        "picks the band of the Gambling Commission's annual fee and application "
        "fee (SI 2017/303 as amended by SI 2026/828). An input, not a charge: "
        "the tier measure of the "
        "annual_fee_bingo and "
        "application_fee_bingo "
        "rows of gov.fees.gambling_commission. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2026/828/made"


class firm_gc_betting_limited_licence_yield(Variable):
    value_type = float
    entity = Firm
    label = (
        "Annual gross gambling yield on the firm's "
        "non-remote general betting (limited) licence"
    )
    documentation = (
        "The annual gross gambling yield on the firm's "
        "non-remote general betting (limited) "
        "operating licence, or that a licence applied for would authorise. It "
        "picks the band of the Gambling Commission's annual fee and application "
        "fee (SI 2017/303 as amended by SI 2026/828). An input, not a charge: "
        "the tier measure of the "
        "annual_fee_betting_limited and "
        "application_fee_betting_limited "
        "rows of gov.fees.gambling_commission. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2026/828/made"


class firm_gc_betting_standard_licence_yield(Variable):
    value_type = float
    entity = Firm
    label = (
        "Annual gross gambling yield on the firm's "
        "non-remote general betting (standard), with gaming machines licence"
    )
    documentation = (
        "The annual gross gambling yield on the firm's "
        "non-remote general betting (standard), with gaming machines "
        "operating licence, or that a licence applied for would authorise. It "
        "picks the band of the Gambling Commission's annual fee and application "
        "fee (SI 2017/303 as amended by SI 2026/828). An input, not a charge: "
        "the tier measure of the "
        "annual_fee_betting_standard and "
        "application_fee_betting_standard "
        "rows of gov.fees.gambling_commission. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2026/828/made"


class firm_gc_betting_standard_no_machines_licence_yield(Variable):
    value_type = float
    entity = Firm
    label = (
        "Annual gross gambling yield on the firm's "
        "non-remote general betting (standard), without gaming machines licence"
    )
    documentation = (
        "The annual gross gambling yield on the firm's "
        "non-remote general betting (standard), without gaming machines "
        "operating licence, or that a licence applied for would authorise. It "
        "picks the band of the Gambling Commission's annual fee and application "
        "fee (SI 2017/303 as amended by SI 2026/828). An input, not a charge: "
        "the tier measure of the "
        "annual_fee_betting_standard_no_machines and "
        "application_fee_betting_standard_no_machines "
        "rows of gov.fees.gambling_commission. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2026/828/made"


class firm_gc_pool_betting_licence_yield(Variable):
    value_type = float
    entity = Firm
    label = "Annual gross gambling yield on the firm's non-remote pool betting licence"
    documentation = (
        "The annual gross gambling yield on the firm's "
        "non-remote pool betting "
        "operating licence, or that a licence applied for would authorise. It "
        "picks the band of the Gambling Commission's annual fee and application "
        "fee (SI 2017/303 as amended by SI 2026/828). An input, not a charge: "
        "the tier measure of the "
        "annual_fee_pool_betting and "
        "application_fee_pool_betting "
        "rows of gov.fees.gambling_commission. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2026/828/made"


class firm_gc_betting_intermediary_licence_yield(Variable):
    value_type = float
    entity = Firm
    label = (
        "Annual gross gambling yield on the firm's "
        "non-remote betting intermediary licence"
    )
    documentation = (
        "The annual gross gambling yield on the firm's "
        "non-remote betting intermediary "
        "operating licence, or that a licence applied for would authorise. It "
        "picks the band of the Gambling Commission's annual fee and application "
        "fee (SI 2017/303 as amended by SI 2026/828). An input, not a charge: "
        "the tier measure of the "
        "annual_fee_betting_intermediary and "
        "application_fee_betting_intermediary "
        "rows of gov.fees.gambling_commission. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2026/828/made"


class firm_gc_adult_gaming_centre_licence_yield(Variable):
    value_type = float
    entity = Firm
    label = "Annual gross gambling yield on the firm's adult gaming centre licence"
    documentation = (
        "The annual gross gambling yield on the firm's "
        "adult gaming centre "
        "operating licence, or that a licence applied for would authorise. It "
        "picks the band of the Gambling Commission's annual fee and application "
        "fee (SI 2017/303 as amended by SI 2026/828). An input, not a charge: "
        "the tier measure of the "
        "annual_fee_adult_gaming_centre and "
        "application_fee_adult_gaming_centre "
        "rows of gov.fees.gambling_commission. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2026/828/made"


class firm_gc_family_entertainment_centre_licence_yield(Variable):
    value_type = float
    entity = Firm
    label = (
        "Annual gross gambling yield on the firm's family entertainment centre licence"
    )
    documentation = (
        "The annual gross gambling yield on the firm's "
        "family entertainment centre "
        "operating licence, or that a licence applied for would authorise. It "
        "picks the band of the Gambling Commission's annual fee and application "
        "fee (SI 2017/303 as amended by SI 2026/828). An input, not a charge: "
        "the tier measure of the "
        "annual_fee_family_entertainment_centre and "
        "application_fee_family_entertainment_centre "
        "rows of gov.fees.gambling_commission. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2026/828/made"


class firm_gc_machine_technical_full_licence_sales(Variable):
    value_type = float
    entity = Firm
    label = (
        "Value of gross annual sales on the firm's "
        "non-remote gaming machine technical (full) licence"
    )
    documentation = (
        "The value of gross annual sales on the firm's "
        "non-remote gaming machine technical (full) "
        "operating licence, or that a licence applied for would authorise. It "
        "picks the band of the Gambling Commission's annual fee and application "
        "fee (SI 2017/303 as amended by SI 2026/828). An input, not a charge: "
        "the tier measure of the "
        "annual_fee_machine_technical_full and "
        "application_fee_machine_technical_full "
        "rows of gov.fees.gambling_commission. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2026/828/made"


class firm_gc_machine_technical_supplier_licence_sales(Variable):
    value_type = float
    entity = Firm
    label = (
        "Value of gross annual sales on the firm's "
        "non-remote gaming machine technical (supplier) licence"
    )
    documentation = (
        "The value of gross annual sales on the firm's "
        "non-remote gaming machine technical (supplier) "
        "operating licence, or that a licence applied for would authorise. It "
        "picks the band of the Gambling Commission's annual fee and application "
        "fee (SI 2017/303 as amended by SI 2026/828). An input, not a charge: "
        "the tier measure of the "
        "annual_fee_machine_technical_supplier and "
        "application_fee_machine_technical_supplier "
        "rows of gov.fees.gambling_commission. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2026/828/made"


class firm_gc_machine_technical_software_licence_sales(Variable):
    value_type = float
    entity = Firm
    label = (
        "Value of gross annual sales on the firm's "
        "non-remote gaming machine technical (software) licence"
    )
    documentation = (
        "The value of gross annual sales on the firm's "
        "non-remote gaming machine technical (software) "
        "operating licence, or that a licence applied for would authorise. It "
        "picks the band of the Gambling Commission's annual fee and application "
        "fee (SI 2017/303 as amended by SI 2026/828). An input, not a charge: "
        "the tier measure of the "
        "annual_fee_machine_technical_software and "
        "application_fee_machine_technical_software "
        "rows of gov.fees.gambling_commission. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2026/828/made"


class firm_gc_gambling_software_licence_sales(Variable):
    value_type = float
    entity = Firm
    label = (
        "Value of gross annual sales on the firm's non-remote gambling software licence"
    )
    documentation = (
        "The value of gross annual sales on the firm's "
        "non-remote gambling software "
        "operating licence, or that a licence applied for would authorise. It "
        "picks the band of the Gambling Commission's annual fee and application "
        "fee (SI 2017/303 as amended by SI 2026/828). An input, not a charge: "
        "the tier measure of the "
        "annual_fee_gambling_software and "
        "application_fee_gambling_software "
        "rows of gov.fees.gambling_commission. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2026/828/made"


class firm_gc_external_lottery_manager_licence_proceeds(Variable):
    value_type = float
    entity = Firm
    label = "Annual proceeds on the firm's non-remote external lottery manager licence"
    documentation = (
        "The annual proceeds on the firm's "
        "non-remote external lottery manager "
        "operating licence, or that a licence applied for would authorise. It "
        "picks the band of the Gambling Commission's annual fee and application "
        "fee (SI 2017/303 as amended by SI 2026/828). An input, not a charge: "
        "the tier measure of the "
        "annual_fee_external_lottery_manager and "
        "application_fee_external_lottery_manager "
        "rows of gov.fees.gambling_commission. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2026/828/made"


class firm_gc_society_lottery_licence_proceeds(Variable):
    value_type = float
    entity = Firm
    label = (
        "Annual proceeds on the firm's society lottery, remote or non-remote licence"
    )
    documentation = (
        "The annual proceeds on the firm's "
        "society lottery, remote or non-remote "
        "operating licence, or that a licence applied for would authorise. It "
        "picks the band of the Gambling Commission's annual fee and application "
        "fee (SI 2017/303 as amended by SI 2026/828). An input, not a charge: "
        "the tier measure of the "
        "annual_fee_society_lottery and "
        "application_fee_society_lottery "
        "rows of gov.fees.gambling_commission. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2026/828/made"


class firm_gc_remote_game_host_licence_yield(Variable):
    value_type = float
    entity = Firm
    label = (
        "Annual gross gambling yield on the firm's "
        "remote casino, bingo or virtual event betting (game host) licence"
    )
    documentation = (
        "The annual gross gambling yield on the firm's "
        "remote casino, bingo or virtual event betting (game host) "
        "operating licence, or that a licence applied for would authorise. It "
        "picks the band of the Gambling Commission's annual fee and application "
        "fee (SI 2017/303 as amended by SI 2026/828). An input, not a charge: "
        "the tier measure of the "
        "annual_fee_remote_game_host and "
        "application_fee_remote_game_host "
        "rows of gov.fees.gambling_commission. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2026/828/made"


class firm_gc_remote_betting_real_events_licence_yield(Variable):
    value_type = float
    entity = Firm
    label = (
        "Annual gross gambling yield on the firm's "
        "remote general betting (real events) licence"
    )
    documentation = (
        "The annual gross gambling yield on the firm's "
        "remote general betting (real events) "
        "operating licence, or that a licence applied for would authorise. It "
        "picks the band of the Gambling Commission's annual fee and application "
        "fee (SI 2017/303 as amended by SI 2026/828). An input, not a charge: "
        "the tier measure of the "
        "annual_fee_remote_betting_real_events and "
        "application_fee_remote_betting_real_events "
        "rows of gov.fees.gambling_commission. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2026/828/made"


class firm_gc_remote_betting_host_real_events_licence_yield(Variable):
    value_type = float
    entity = Firm
    label = (
        "Annual gross gambling yield on the firm's "
        "remote general betting (host) (real events) licence"
    )
    documentation = (
        "The annual gross gambling yield on the firm's "
        "remote general betting (host) (real events) "
        "operating licence, or that a licence applied for would authorise. It "
        "picks the band of the Gambling Commission's annual fee and application "
        "fee (SI 2017/303 as amended by SI 2026/828). An input, not a charge: "
        "the tier measure of the "
        "annual_fee_remote_betting_host_real_events and "
        "application_fee_remote_betting_host_real_events "
        "rows of gov.fees.gambling_commission. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2026/828/made"


class firm_gc_remote_pool_betting_licence_yield(Variable):
    value_type = float
    entity = Firm
    label = "Annual gross gambling yield on the firm's remote pool betting licence"
    documentation = (
        "The annual gross gambling yield on the firm's "
        "remote pool betting "
        "operating licence, or that a licence applied for would authorise. It "
        "picks the band of the Gambling Commission's annual fee and application "
        "fee (SI 2017/303 as amended by SI 2026/828). An input, not a charge: "
        "the tier measure of the "
        "annual_fee_remote_pool_betting and "
        "application_fee_remote_pool_betting "
        "rows of gov.fees.gambling_commission. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2026/828/made"


class firm_gc_remote_betting_intermediary_licence_yield(Variable):
    value_type = float
    entity = Firm
    label = (
        "Annual gross gambling yield on the firm's remote betting intermediary licence"
    )
    documentation = (
        "The annual gross gambling yield on the firm's "
        "remote betting intermediary "
        "operating licence, or that a licence applied for would authorise. It "
        "picks the band of the Gambling Commission's annual fee and application "
        "fee (SI 2017/303 as amended by SI 2026/828). An input, not a charge: "
        "the tier measure of the "
        "annual_fee_remote_betting_intermediary and "
        "application_fee_remote_betting_intermediary "
        "rows of gov.fees.gambling_commission. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2026/828/made"


class firm_gc_remote_trading_room_licence_yield(Variable):
    value_type = float
    entity = Firm
    label = (
        "Annual gross gambling yield on the firm's "
        "remote betting intermediary (trading room only) licence"
    )
    documentation = (
        "The annual gross gambling yield on the firm's "
        "remote betting intermediary (trading room only) "
        "operating licence, or that a licence applied for would authorise. It "
        "picks the band of the Gambling Commission's annual fee and application "
        "fee (SI 2017/303 as amended by SI 2026/828). An input, not a charge: "
        "the tier measure of the "
        "annual_fee_remote_trading_room and "
        "application_fee_remote_trading_room "
        "rows of gov.fees.gambling_commission. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2026/828/made"


class firm_gc_remote_machine_technical_full_licence_sales(Variable):
    value_type = float
    entity = Firm
    label = (
        "Value of gross annual sales on the firm's "
        "remote gaming machine technical (full) licence"
    )
    documentation = (
        "The value of gross annual sales on the firm's "
        "remote gaming machine technical (full) "
        "operating licence, or that a licence applied for would authorise. It "
        "picks the band of the Gambling Commission's annual fee and application "
        "fee (SI 2017/303 as amended by SI 2026/828). An input, not a charge: "
        "the tier measure of the "
        "annual_fee_remote_machine_technical_full and "
        "application_fee_remote_machine_technical_full "
        "rows of gov.fees.gambling_commission. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2026/828/made"


class firm_gc_remote_machine_technical_supplier_licence_sales(Variable):
    value_type = float
    entity = Firm
    label = (
        "Value of gross annual sales on the firm's "
        "remote gaming machine technical (supplier) licence"
    )
    documentation = (
        "The value of gross annual sales on the firm's "
        "remote gaming machine technical (supplier) "
        "operating licence, or that a licence applied for would authorise. It "
        "picks the band of the Gambling Commission's annual fee and application "
        "fee (SI 2017/303 as amended by SI 2026/828). An input, not a charge: "
        "the tier measure of the "
        "annual_fee_remote_machine_technical_supplier and "
        "application_fee_remote_machine_technical_supplier "
        "rows of gov.fees.gambling_commission. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2026/828/made"


class firm_gc_remote_machine_technical_software_licence_sales(Variable):
    value_type = float
    entity = Firm
    label = (
        "Value of gross annual sales on the firm's "
        "remote gaming machine technical (software) licence"
    )
    documentation = (
        "The value of gross annual sales on the firm's "
        "remote gaming machine technical (software) "
        "operating licence, or that a licence applied for would authorise. It "
        "picks the band of the Gambling Commission's annual fee and application "
        "fee (SI 2017/303 as amended by SI 2026/828). An input, not a charge: "
        "the tier measure of the "
        "annual_fee_remote_machine_technical_software and "
        "application_fee_remote_machine_technical_software "
        "rows of gov.fees.gambling_commission. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2026/828/made"


class firm_gc_remote_gambling_software_licence_sales(Variable):
    value_type = float
    entity = Firm
    label = "Value of gross annual sales on the firm's remote gambling software licence"
    documentation = (
        "The value of gross annual sales on the firm's "
        "remote gambling software "
        "operating licence, or that a licence applied for would authorise. It "
        "picks the band of the Gambling Commission's annual fee and application "
        "fee (SI 2017/303 as amended by SI 2026/828). An input, not a charge: "
        "the tier measure of the "
        "annual_fee_remote_gambling_software and "
        "application_fee_remote_gambling_software "
        "rows of gov.fees.gambling_commission. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2026/828/made"


class firm_gc_remote_external_lottery_manager_licence_proceeds(Variable):
    value_type = float
    entity = Firm
    label = "Annual proceeds on the firm's remote external lottery manager licence"
    documentation = (
        "The annual proceeds on the firm's "
        "remote external lottery manager "
        "operating licence, or that a licence applied for would authorise. It "
        "picks the band of the Gambling Commission's annual fee and application "
        "fee (SI 2017/303 as amended by SI 2026/828). An input, not a charge: "
        "the tier measure of the "
        "annual_fee_remote_external_lottery_manager and "
        "application_fee_remote_external_lottery_manager "
        "rows of gov.fees.gambling_commission. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2026/828/made"
