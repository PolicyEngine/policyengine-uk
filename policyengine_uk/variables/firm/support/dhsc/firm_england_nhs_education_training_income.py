from policyengine_uk.model_api import *


class firm_england_nhs_education_training_income(Variable):
    value_type = float
    entity = Firm
    label = "Education and training tariff income (England)"
    documentation = (
        "An amount supplied, not a computed rule: education and training "
        "tariff income the firm received in the year for clinical "
        "placements and medical training posts in England. National tariffs "
        "are adjusted by each provider's market forces factor and salary "
        "grade, so no one schedule binds every provider. Treatment income "
        "is in firm_england_nhs_treatment_income. Revenue for a service "
        "sold to the state, not support: a term of the "
        "firm_public_service_income memo, which is in no total. Defaults to "
        "0. Exclude the foundation trainee pharmacist grant, which is in "
        "firm_foundation_trainee_pharmacist_grant_receipt."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.gov.uk/government/publications/healthcare-education-and-training-tariffs-2026-to-2027/education-and-training-tariffs-2026-to-2027"
