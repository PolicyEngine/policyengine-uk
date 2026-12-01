from policyengine_uk.model_api import *


class is_eligible_for_uc_childcare_costs(Variable):
    value_type = bool
    entity = Person
    label = (
        "Child or qualifying young person eligible for Universal Credit childcare costs"
    )
    documentation = (
        "The claimant is responsible for the child or qualifying young person. "
        "For a qualifying young person, charges qualify before 1 September "
        "following their 16th birthday. The annual model counts someone whose "
        "eligibility extends into the fiscal year."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/33",
        "https://www.legislation.gov.uk/nisr/2016/216/regulation/34",
    )

    def formula(person, period, parameters):
        dependent = person(
            "is_child_or_qualifying_young_person_for_universal_credit", period
        ) & ~person("is_uc_claimant", period)
        within_childcare_age = person("is_child_for_universal_credit", period) | person(
            "is_before_first_september_following_16th_birthday", period
        )
        return dependent & within_childcare_age
