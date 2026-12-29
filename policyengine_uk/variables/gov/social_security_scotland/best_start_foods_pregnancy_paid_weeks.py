from policyengine_uk.model_api import *


class best_start_foods_pregnancy_paid_weeks(Variable):
    label = "Weeks of pregnancy eligible for Best Start Foods during the fiscal year"
    documentation = (
        "Number of weeks during the fiscal year when the claimant is pregnant "
        "and entitled to Best Start Foods credit. Survey data does not "
        "currently record this input. "
        "If the pregnancy spans fiscal years, enter the eligible weeks "
        "in each year separately. A year left blank counts as no weeks."
    )
    value_type = int
    entity = Person
    definition_period = YEAR
    unit = "week"
    reference = "https://www.legislation.gov.uk/ssi/2019/193/regulation/13"
