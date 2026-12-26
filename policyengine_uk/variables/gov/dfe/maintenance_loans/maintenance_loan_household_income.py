from policyengine_uk.model_api import *
from policyengine_uk.utils.supplied_inputs import supplied_by, supplied_input
from policyengine_uk.variables.gov.dfe.maintenance_loans.maintenance_loan_living_arrangement import (
    MaintenanceLoanLivingArrangement,
    can_use_parent_evidence,
)
import numpy as np


def parents_income(person, period):
    """For an entered parental home, prefer the usual sponsor if eligible."""
    age = person("age", period)
    index = person("adult_index", period)
    student = person("maintenance_loan_in_higher_education", period) | person(
        "in_HE", period
    )
    income = person("maintenance_loan_candidate_benunit_income", period)
    # Start with the oldest adult, then prefer the first and finally the
    # second adult in the usual sponsor window, as maintenance_loan_sponsor_income does.
    result = 0
    for rank in (1, 2):
        candidate = index == rank
        gap = person.household.max(candidate * age) - age
        usual = person.household.any(candidate & ~student) & (gap <= 35)
        eligible = (gap >= 15) & ((rank == 1) | usual)
        result = where(eligible, person.household.sum(candidate * income), result)
    return result


class maintenance_loan_household_income(Variable):
    value_type = float
    entity = Person
    label = "Maintenance loan assessed household income"
    documentation = (
        "Student Finance England-style household income for maintenance loan assessment. "
        "This can be set explicitly in simulations. By default, the model estimates income. "
        "An at-home entry for a dependent student in a separate unit can identify "
        "a sponsor even in rented homes or with older parents. Prefer the usual "
        "sponsor among adults at least 15 years older, then the oldest adult. "
        "Dependent students use sponsor income from a selected older household benefit unit, "
        "plus their own benefit-unit income; otherwise the model uses benefit-unit net income before Gift Aid adjustments. "
        "A student is dependent only if none of the independence tests the model can see applies "
        "(Education (Student Support) Regulations 2011 Sch 4 para 2(1)): aged under 25 on the first "
        "day of the academic year (para 2(1)(a)), not in a couple (a proxy for para 2(1)(b)), and "
        "not a parent (a proxy for para 2(1)(j))."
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
        # Only a supplied tenure (for this year or carried forward from an
        # earlier one) shows renting; the default tenure is not evidence.
        has_explicit_tenure = supplied_by(person.household, "tenure_type", period)
        is_renting = (
            person.benunit("benunit_is_renting", period)
            if has_explicit_tenure
            else np.zeros_like(has_sponsor, dtype=bool)
        )
        benunit_income = person.benunit.sum(
            person.benunit.members("net_income", period)
        )
        dependent_student_proxy = (
            in_higher_education
            & has_sponsor
            & under_independent_age
            & np.logical_not(is_couple)
            & np.logical_not(is_household_head)
            & np.logical_not(is_parent)
            & np.logical_not(is_renting)
        )
        entered = supplied_input(person, "maintenance_loan_living_arrangement", period)
        if entered is not None:
            # For a dependent student in a separate unit, the existing proxy
            # above is also exactly when the residence formula predicts home.
            # Compare each person's entry with that prediction, not the whole array.
            new_home = (
                (entered == MaintenanceLoanLivingArrangement.LIVING_WITH_PARENTS)
                & ~dependent_student_proxy
                & in_higher_education
                & under_independent_age
                & ~is_couple
                & ~is_parent
                & person("is_claimant_or_partner", period)
                & can_use_parent_evidence(person, period)
            )
            sponsor_income = where(
                new_home, parents_income(person, period), sponsor_income
            )
            dependent_student_proxy |= new_home
        return where(
            dependent_student_proxy,
            sponsor_income + benunit_income,
            benunit_income,
        )
