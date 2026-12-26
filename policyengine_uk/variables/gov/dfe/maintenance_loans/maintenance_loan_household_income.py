from policyengine_uk.model_api import *
from policyengine_uk.utils.supplied_inputs import supplied_by
from policyengine_uk.variables.gov.dfe.maintenance_loans.maintenance_loan_student_own_pay import (
    without_own_pay,
)
import numpy as np


class maintenance_loan_household_income(Variable):
    value_type = float
    entity = Person
    label = "Maintenance loan assessed household income"
    documentation = (
        "Student Finance England-style household income for maintenance loan assessment. "
        "This can be set explicitly in simulations. By default, the model uses a proxy: "
        "dependent students use sponsor income from a selected older household benefit unit, "
        "plus their own benefit-unit income; otherwise the model uses benefit-unit net income before Gift Aid adjustments. "
        "The student's own pay is left out (maintenance_loan_student_own_pay). "
        "A student is dependent only if none of the independence tests the model can see applies "
        "(Education (Student Support) Regulations 2011 Sch 4 para 2(1)): aged under 25 on the first "
        "day of the academic year (para 2(1)(a)), not in a couple (a proxy for para 2(1)(b)), "
        "not a care leaver (para 2(1)(f)), and not a parent (a proxy for para 2(1)(j))."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2011/1986/schedule/4"

    def formula(person, period, parameters):
        p = parameters(period).gov.dfe.maintenance_loans
        in_higher_education = person("maintenance_loan_in_higher_education", period)
        has_sponsor = person("maintenance_loan_has_sponsor", period)
        sponsor_income = person("maintenance_loan_sponsor_income", period)
        # Sch 4 para 2(1)(a): a student aged 25 or over on the first day of the
        # academic year is independent.
        under_independent_age = person("age", period) < p.independent_student_age
        is_couple = person.benunit("is_couple", period)
        is_household_head = person("is_resolved_household_head", period)
        is_parent = person("is_parent", period)
        is_care_leaver = person("maintenance_loan_care_leaver", period)
        # Only a supplied tenure (for this year or carried forward from an
        # earlier one) shows renting; the default tenure is not evidence.
        has_explicit_tenure = supplied_by(person.household, "tenure_type", period)
        is_renting = (
            person.benunit("benunit_is_renting", period)
            if has_explicit_tenure
            else np.zeros_like(has_sponsor, dtype=bool)
        )
        benunit_income = without_own_pay(
            person,
            period,
            person.benunit.sum(person.benunit.members("net_income", period)),
        )
        dependent_student_proxy = (
            in_higher_education
            & has_sponsor
            & under_independent_age
            & np.logical_not(is_couple)
            & np.logical_not(is_household_head)
            & np.logical_not(is_parent)
            & np.logical_not(is_care_leaver)
            & np.logical_not(is_renting)
        )
        return where(
            dependent_student_proxy,
            sponsor_income + benunit_income,
            benunit_income,
        )
