from policyengine_uk.model_api import *


def sponsor_benunit_amount(person, period, benunit_amount):
    """The sponsor's value of ``benunit_amount``, a benefit unit total held by
    each member. Nil for a person with no sponsor in the household."""
    household = person.household
    age = person("age", period)
    in_higher_education = person("maintenance_loan_in_higher_education", period)
    adult_index = person("adult_index", period)
    in_he = in_higher_education | person("in_HE", period)

    sponsor_candidate = np.logical_not(in_he) & (age >= 29)
    head_candidate = sponsor_candidate & (adult_index == 1)
    second_candidate = sponsor_candidate & (adult_index == 2)

    head_age = household.max(head_candidate * age)
    second_age = household.max(second_candidate * age)
    head_amount = household.sum(head_candidate * benunit_amount)
    second_amount = household.sum(second_candidate * benunit_amount)

    head_eligible = (head_age >= age + 10) & (head_age <= age + 35)
    second_eligible = (second_age >= age + 10) & (second_age <= age + 35)

    has_sponsor = in_higher_education & (head_eligible | second_eligible)
    return where(has_sponsor, where(second_eligible, second_amount, head_amount), 0)


class maintenance_loan_sponsor_income(Variable):
    value_type = float
    entity = Person
    label = "Maintenance loan sponsor income"
    documentation = (
        "Proxy sponsor income used for maintenance loan assessment. "
        "This captures the selected sponsor benefit unit's income. "
        "A positive entry counts wherever the parents live. Where the model cannot find the parents, "
        "enter LIVING_WITH_PARENTS for a dependent student at home to confirm a zero. Enter "
        "the parents' residual income after £1,130 for each other dependent child (Education (Student Support) "
        "Regulations 2011 Sch 4 paras 3 and 5). An entry for one student sets it to nothing for every other student "
        "in the simulation without one, unless the model finds that student's parents."
    )
    definition_period = YEAR
    unit = GBP

    def formula(person, period, parameters):
        return sponsor_benunit_amount(
            person, period, person("maintenance_loan_candidate_benunit_income", period)
        )
