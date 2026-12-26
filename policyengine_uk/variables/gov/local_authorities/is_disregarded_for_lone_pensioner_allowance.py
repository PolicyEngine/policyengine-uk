from policyengine_uk.model_api import *


class is_disregarded_for_lone_pensioner_allowance(Variable):
    value_type = bool
    entity = Person
    label = "Disregarded for Lone Pensioner Allowance"
    documentation = (
        "Whether this resident is ignored in deciding if someone aged 70 or "
        "over lives alone: anyone under 18 (paragraph 6 of the Schedule), an "
        "adult for whom another person is entitled to Child Benefit "
        "(paragraph 7), and anyone supplied as "
        "has_other_lone_pensioner_allowance_disregard. Child Benefit needs a "
        "claim, so paragraph 7 reads would_claim_child_benefit; choosing not "
        "to be paid because of the High Income Child Benefit Charge doesn't "
        "end the entitlement. Paragraph 7 also covers an adult for whom "
        "Child Benefit would be due but for one exclusion (paragraph 1(1)(f) "
        "of Schedule 9 to the 1992 Act); supply the other input for them."
    )
    definition_period = YEAR
    reference = "https://www.legislation.gov.uk/nisr/2008/124/schedule"

    def formula(person, period, parameters):
        child = person("age", period) < 18
        child_benefit_adult = person(
            "is_child_benefit_payable_for_person", period
        ) & person.benunit("would_claim_child_benefit", period)
        other = person("has_other_lone_pensioner_allowance_disregard", period)
        return child | child_benefit_adult | other
