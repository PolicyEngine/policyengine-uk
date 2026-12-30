from policyengine_uk.model_api import *


class targeted_childcare_first_term(Variable):
    value_type = int
    entity = Person
    label = "First qualifying term for a two-year-old childcare place"
    definition_period = YEAR
    documentation = (
        "First term funded on eligibility grounds for this child, before the "
        "birthday test. Enter 1 for April, 2 for September, 3 for January "
        "or 4 if the first start is next April. Zero leaves timing to age "
        "alone. Use the earliest qualifying route, including care, DLA or "
        "an EHC plan. Supply the qualifying facts as well as the term."
    )
    reference = "https://www.legislation.gov.uk/uksi/2014/2147/regulation/4"
