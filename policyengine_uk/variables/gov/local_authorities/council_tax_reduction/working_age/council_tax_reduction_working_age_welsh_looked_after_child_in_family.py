from policyengine_uk.model_api import *


class council_tax_reduction_working_age_welsh_looked_after_child_in_family(Variable):
    value_type = bool
    entity = Person
    label = "Welsh authority counts a visiting looked-after child for working-age Council Tax Reduction"
    documentation = (
        "Whether the Welsh authority treats this child or young person as a "
        "member of the applicant's household under regulation 8(4). Supply "
        "true when the child lives with the applicant for part or all of the "
        "assessed week and the authority considers this treatment reasonable."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/wsi/2012/3144/regulation/8/made",
        "https://www.legislation.gov.uk/wsi/2013/3029/regulation/8",
    )
