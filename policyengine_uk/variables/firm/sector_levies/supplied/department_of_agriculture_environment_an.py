from policyengine_uk.model_api import *


class firm_ni_animal_health_fees_other_paid(Variable):
    value_type = float
    entity = Firm
    label = "NI poultry and zoonoses fees not computed by a row"
    documentation = (
        "An amount supplied by the firm, not a computed rule: DAERA poultry "
        "health and zoonoses fees in Northern Ireland other than the rows "
        "of gov.fees.department_of_agriculture_environment_an: laboratory "
        "examination of official salmonella samples (£16.93 to £34.44 by "
        "flock type) and NIPHAS re-inspections charged at cost. A term of "
        "firm_statutory_fees through the fee table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/nisr/2011/71"
