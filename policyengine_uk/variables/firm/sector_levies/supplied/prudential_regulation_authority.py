from policyengine_uk.model_api import *


class firm_pra_one_off_fees_other_paid(Variable):
    value_type = float
    entity = Firm
    label = "PRA one-off fees not computed by a row"
    documentation = (
        "An amount supplied by the firm, not a computed rule: PRA one-off "
        "fees other than the named authorisation, variation, Part VII "
        "transfer and section 192Q rows of "
        "gov.fees.prudential_regulation_authority: CRR model applications "
        "(Fees Part Table D, £35,000 to £380,000), Solvency II internal "
        "model applications (Table E) and special project fees for "
        "restructuring billed by the hour (£70 to £430 an hour by grade, "
        "plus third-party costs). A term of firm_statutory_fees through the "
        "fee table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.prarulebook.co.uk/pra-rules/fees"
