from policyengine_uk.model_api import *


class firm_ni_planning_application_fees_other_paid(Variable):
    value_type = float
    entity = Firm
    label = "NI planning application fees not computed by a row"
    documentation = (
        "An amount supplied by the firm, not a computed rule: Northern "
        "Ireland planning application fees other than the rows of "
        "gov.fees.district_councils_and_the_department_for, such as change "
        "of use to dwellings (£842 plus £307) and the other categories of "
        "SR 2015/73 as amended by SR 2025/49. A term of firm_statutory_fees "
        "through the fee table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/nisr/2025/49/made"
