from policyengine_uk.model_api import *


class childcare_grant_assessed_dependants_income(Variable):
    value_type = float
    entity = Person
    label = "Childcare Grant assessed dependants' income"
    documentation = (
        "Enter the nonnegative total dependants' income already assessed in "
        "pounds and pence for the prior financial year under regulation 47. "
        "Supply the assessment on the applicant whose relevant adult "
        "dependants' residual income and dependent children's net income it "
        "covers. Use this input only for applicants covered by the continuing "
        "England 2011 Student Finance rules and eligible for the full year. "
        "Use this input from 2025 onwards when no further household "
        "contribution applies. Use it for a single claimant when all "
        "age-eligible dependent children need care for 52 weeks, and set "
        "would_claim_childcare_grant to false for the other parent. "
        "Entering one assessment alone does not select the claimant. "
        "Entering one for each of two student parents who claim halves each "
        "parent's grant (regulation 47(5)). "
        "The model uses its 52-week annual convention and the academic year "
        "opening in the model year, such as 2026/27 for 2026. Supply each "
        "year's assessment separately. Negative values mean the assessment "
        "is missing, with -1 as the default. Zero is a reported assessment."
    )
    definition_period = YEAR
    unit = GBP
    default_value = -1
    set_input = set_input_dispatch_by_period
    reference = "https://www.legislation.gov.uk/uksi/2011/1986/regulation/47"

    def formula(person, period, parameters):
        # The assessment belongs to one year, so suppress Core's input carry-over.
        return person.filled_array(-1)
