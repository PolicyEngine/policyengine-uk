from policyengine_uk.model_api import *


class childcare_grant_eligible_before_income(Variable):
    value_type = bool
    entity = Person
    label = "Eligible for Childcare Grant before the income test"
    documentation = (
        "Whether the person meets every condition of childcare_grant_eligible "
        "but the one on the income of their dependants. From 2019 a Universal "
        "Credit childcare element rules the grant out only with an award. "
        "Before 2019 the element alone still does, because the model doesn't "
        "yet take a partner's income off the charges for those years."
    )
    definition_period = YEAR
    defined_for = "would_claim_childcare_grant"
    reference = "https://www.legislation.gov.uk/uksi/2011/1986/regulation/45"

    def formula(person, period, parameters):
        in_england = (
            person.household("country", period)
            == person.household("country", period).possible_values.ENGLAND
        )
        is_parent = person("is_parent", period)
        is_full_time_student = person("childcare_grant_full_time_student", period)
        student_finance_eligible = person(
            "childcare_grant_student_finance_eligible", period
        )
        receives_postgraduate_loan = person(
            "childcare_grant_receives_postgraduate_loan", period
        )
        uses_qualifying_provider = person(
            "childcare_grant_uses_qualifying_provider", period
        )

        benunit = person.benunit
        eligible_children = benunit("childcare_grant_eligible_children", period)

        tax_free_childcare = benunit.sum(benunit.members("tax_free_childcare", period))
        wtc_childcare = benunit("WTC_childcare_element", period)
        # Regulation 45(3)(b): an element alone is not an award.
        uc_childcare = benunit("uc_childcare_element", period) > 0
        if period.start.year >= 2019 and uc_childcare.any():
            uc_childcare = uc_childcare & (benunit("universal_credit", period) > 0)
        nhs_childcare_support = benunit.any(
            benunit.members("childcare_grant_receives_nhs_childcare_support", period)
        )

        has_incompatible_support = (
            (tax_free_childcare > 0)
            | (wtc_childcare > 0)
            | uc_childcare
            | nhs_childcare_support
        )

        return (
            in_england
            & is_parent
            & (eligible_children > 0)
            & is_full_time_student
            & student_finance_eligible
            & ~receives_postgraduate_loan
            & ~has_incompatible_support
            & uses_qualifying_provider
        )
