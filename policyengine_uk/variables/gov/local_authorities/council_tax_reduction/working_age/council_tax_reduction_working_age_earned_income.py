from policyengine_uk.model_api import *


class council_tax_reduction_working_age_earned_income(Variable):
    value_type = float
    entity = BenUnit
    label = "Working-age Council Tax Reduction net earned income"
    documentation = (
        "Annual net earnings of the applicant and partner for a working-age "
        "Council Tax Reduction claim in Scotland or Wales, before earnings "
        "disregards: the sum of each person's net earnings (see "
        "council_tax_reduction_working_age_person_earned_income)."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ssi/2021/249/part/6/chapter/3",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/6",
    )
    adds = ["council_tax_reduction_working_age_person_earned_income"]
