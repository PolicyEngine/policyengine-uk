from policyengine_uk.model_api import *
from policyengine_uk.utils.single_precision import exact_amount


class student_support_dependants_income(Variable):
    value_type = float
    entity = Person
    label = "Income of a student's dependants for the grants for dependants"
    documentation = (
        "The income that regulation 47 of the Education (Student Support) "
        "Regulations 2011 sets against Parents' Learning Allowance and Adult "
        "Dependants' Grant: the residual income of the student's partner and "
        "any adult dependants and the net income of the dependent children, "
        "added together. The student's own income is not part of it. The model "
        "uses this year's net income of the other members of the student's "
        "benefit unit in place of the prior financial year's residual income, "
        "and adds the income entered for a non-partner adult dependant."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2011/1986/regulation/47"

    def formula(person, period, parameters):
        # Add the exact pence that the stored 32-bit amounts stand for.
        members_income = exact_amount(person.benunit.members("net_income", period))
        own_income = exact_amount(person("net_income", period))
        others_income = person.benunit.sum(members_income) - own_income
        other_adult_income = person(
            "adult_dependants_grant_has_other_adult_dependant", period
        ) * exact_amount(person("adult_dependants_grant_other_adult_income", period))
        return others_income + other_adult_income
