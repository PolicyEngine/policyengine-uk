from policyengine_uk.model_api import *
from policyengine_uk.utils.supplied_inputs import supplied_by


class maintenance_loan_uses_sponsor_income(Variable):
    value_type = bool
    entity = Person
    label = "Student assessed on a sponsor's income"
    documentation = (
        "Whether the model counts the income of an older household member's "
        "benefit unit as a student's parents' income. "
        "A student is dependent only if none of the independence tests the model can see applies "
        "(Education (Student Support) Regulations 2011 Sch 4 para 2(1)): aged under 25 on the first "
        "day of the academic year (para 2(1)(a)), not in a couple (a proxy for para 2(1)(b)), and "
        "not a parent (a proxy for para 2(1)(j))."
    )
    definition_period = YEAR
    reference = "https://www.legislation.gov.uk/uksi/2011/1986/schedule/4"

    def formula(person, period, parameters):
        p = parameters(period).gov.dfe.maintenance_loans
        in_higher_education = person("maintenance_loan_in_higher_education", period)
        has_sponsor = person("maintenance_loan_has_sponsor", period)
        # Sch 4 para 2(1)(a): a student aged 25 or over on the first day of the
        # academic year is independent.
        under_independent_age = person("age", period) < p.independent_student_age
        is_couple = person.benunit("is_couple", period)
        is_household_head = person("is_resolved_household_head", period)
        is_parent = person("is_parent", period)
        # Only a supplied tenure (for this year or carried forward from an
        # earlier one) shows renting; the default tenure is not evidence.
        has_explicit_tenure = supplied_by(person.household, "tenure_type", period)
        is_renting = (
            person.benunit("benunit_is_renting", period)
            if has_explicit_tenure
            else np.zeros_like(has_sponsor, dtype=bool)
        )
        return (
            in_higher_education
            & has_sponsor
            & under_independent_age
            & np.logical_not(is_couple)
            & np.logical_not(is_household_head)
            & np.logical_not(is_parent)
            & np.logical_not(is_renting)
        )
