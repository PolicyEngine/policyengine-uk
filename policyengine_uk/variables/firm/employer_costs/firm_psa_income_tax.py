from policyengine_uk.model_api import *


class firm_psa_income_tax(Variable):
    value_type = float
    entity = Firm
    label = "Firm PAYE settlement agreement income tax"
    documentation = (
        "Total income tax, grossed up, for which the firm is accountable "
        "under its PAYE settlement agreements, as it enters the Class 1B "
        "base (SSCBA 1992 s.10A(2)(b)). Defaults to 0. firm_paye_settlement_tax "
        "computes the same tax from the items by rate group and is not added "
        "to this input, so supply the same amount in both."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/1992/4/section/10A"
