from policyengine_uk.model_api import *


class firm_cir_unused_interest_allowance_brought_forward(Variable):
    value_type = float
    entity = Firm
    label = "Firm unused interest allowance brought forward"
    documentation = (
        "Interest allowance of earlier periods of account that is available in "
        "this year under sections 393 to 395 of TIOPA 2010: unused in earlier "
        "periods, unexpired (allowance expires 5 years after the period that "
        "generated it), and available only where a full interest restriction "
        "return was submitted and no abbreviated return election had effect for "
        "the periods concerned. It adds to the interest capacity (section "
        "392(1)) but not to the interest reactivation cap. Amount supplied. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 0
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2010/8/section/392",
        "https://www.legislation.gov.uk/ukpga/2010/8/section/393",
        "https://www.legislation.gov.uk/ukpga/2010/8/section/395",
    )
