from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_woodland_management_plan_hectares(Variable):
    value_type = float
    entity = Firm
    label = "Woodland covered by a PA3 woodland management plan grant in the year"
    documentation = (
        "Eligible woodland, in hectares, covered by the woodland management "
        "plan for which the Rural Payments Agency paid the firm a PA3 grant "
        "in the year (newly planted woodland under 10 years old counts up to "
        "20%). Taken as one plan. Read by "
        "firm_woodland_management_plan_receipt. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = "hectare"
    reference = "https://www.gov.uk/government/publications/pa3-woodland-management-plan-2026/applicants-guide-pa3-woodland-management-plan-2026"
