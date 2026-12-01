from policyengine_uk.model_api import *


class council_tax_reduction_scottish_inpatient_weeks(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    label = "Weeks of free inpatient treatment for Scottish Council Tax Reduction"
    documentation = (
        "Weeks, including partial weeks, of current free inpatient treatment for the Scottish "
        "working-age enhanced disability premium. Supply zero if the person "
        "is not a patient as defined in Schedule 1 paragraph 14(3)(b)."
    )
    reference = "https://www.legislation.gov.uk/ssi/2021/249/schedule/1/paragraph/14"
