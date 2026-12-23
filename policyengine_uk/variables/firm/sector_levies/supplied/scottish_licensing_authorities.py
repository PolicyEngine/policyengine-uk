from policyengine_uk.model_api import *


class firm_short_term_let_licence_fees_paid(Variable):
    value_type = float
    entity = Firm
    label = "Scottish short-term let licence fees"
    documentation = (
        "An amount supplied by the firm, not a computed rule: the "
        "short-term let licence fees the firm paid Scottish councils under "
        "the Civic Government (Scotland) Act 1982 (Licensing of Short-term "
        "Lets) Order 2022. Each council sets reasonable fees to meet its "
        "costs; there is no national amount or cap. A term of "
        "firm_statutory_fees through the fee table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/ssi/2022/32/article/7"


class firm_civic_government_licence_fees_paid(Variable):
    value_type = float
    entity = Firm
    label = "Scottish civic government licence fees"
    documentation = (
        "An amount supplied by the firm, not a computed rule: the civic "
        "government licence fees the firm paid Scottish councils for "
        "licences under Parts I and II of the Civic Government (Scotland) "
        "Act 1982 (such as street trader, late hours catering, second-hand "
        "dealer, metal dealer, public entertainment, market operator, taxi "
        "and private hire car, and booking office licences), other than "
        "short-term let licences. Each council sets reasonable fees to meet "
        "its costs; there is no national maximum. A term of "
        "firm_statutory_fees through the fee table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://legislation.gov.uk/ukpga/1982/45/schedule/1/crossheading/fees"
