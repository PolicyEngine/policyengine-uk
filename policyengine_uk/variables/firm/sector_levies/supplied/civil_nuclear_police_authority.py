from policyengine_uk.model_api import *


class firm_civil_nuclear_constabulary_charges_paid(Variable):
    value_type = float
    entity = Firm
    label = "Civil Nuclear Constabulary charges"
    documentation = (
        "An amount supplied by the firm, not a computed rule: what the firm "
        "paid the Civil Nuclear Police Authority for the services of the "
        "Civil Nuclear Constabulary at its site or for its material. The "
        "charge is agreed with each operator or, failing that, set by the "
        "Secretary of State (Energy Act 2004 s.60), so there is no published "
        "rate. Great Britain. A term of firm_statutory_fees through the fee "
        "table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/2004/20/section/60"
