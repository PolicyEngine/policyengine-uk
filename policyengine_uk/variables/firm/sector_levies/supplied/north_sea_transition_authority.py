from policyengine_uk.model_api import *


class firm_nsta_fees_other_paid(Variable):
    value_type = float
    entity = Firm
    label = "NSTA fees not computed by a row"
    documentation = (
        "An amount supplied by the firm, not a computed rule: North Sea "
        "Transition Authority fees other than the levy and the application "
        "fee rows of gov.fees.north_sea_transition_authority: the licence "
        "application fees in SI 2016/904 reg 7 that SI 2026/181 did not "
        "amend (for example the offshore production licence application "
        "fee). A term of firm_statutory_fees through the fee table. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2026/181/made"


class firm_petroleum_licence_rentals_paid(Variable):
    value_type = float
    entity = Firm
    label = "Petroleum licence rentals"
    documentation = (
        "An amount supplied by the firm, not a computed rule: the yearly "
        "rentals the firm pays for its petroleum licences, charged per "
        "square km of licensed area at the escalating rate in each "
        "production licence's terms, or as detailed in an exploration "
        "licence. A term of firm_statutory_fees through the fee table. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.nstauthority.co.uk/licensing-consents/types-of-licence"
