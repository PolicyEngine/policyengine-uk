from policyengine_uk.model_api import *


class firm_london_special_treatment_licence_fees_paid(Variable):
    value_type = float
    entity = Firm
    label = "London special treatment licence fees"
    documentation = (
        "An amount supplied by the firm, not a computed rule: the special "
        "treatment licence fees the firm paid London borough councils "
        "(other than the City) for the grant, renewal, transfer or "
        "variation of licences for massage, manicure, tattooing, piercing, "
        "saunas and similar treatments (London Local Authorities Act 1991 "
        "Part II). Each borough sets a reasonable fee. A term of "
        "firm_statutory_fees through the fee table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukla/1991/13/part/II"
