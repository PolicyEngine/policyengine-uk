from policyengine_uk.model_api import *
from policyengine_uk.utils.single_precision import whole_pence
from policyengine_uk.utils.supplied_inputs import replaces_definition, supplied_by
from policyengine_uk.variables.gov.dfe.maintenance_loans.maintenance_loan_sponsor_income import (
    maintenance_loan_sponsor_income,
    of_sponsor_benunit,
    sponsor_benunit_income,
)
from policyengine_uk.variables.gov.dfe.maintenance_loans.maintenance_loan_student_own_pay import (
    loss_relief_in_net_income,
    without_own_pay,
)
import numpy as np


def _assessed_income(person, period, parameters, sponsor_income, benunit_income):
    """The family's income, with the sponsor's added for a dependent student."""
    p = parameters(period).gov.dfe.maintenance_loans
    in_higher_education = person("maintenance_loan_in_higher_education", period)
    has_sponsor = person("maintenance_loan_has_sponsor", period)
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


def _income_with_own_pay(person, period, parameters):
    if replaces_definition(person, maintenance_loan_sponsor_income, period):
        sponsor_income = person("maintenance_loan_sponsor_income", period)
    else:
        sponsor_income, _ = sponsor_benunit_income(person, period)
    return _assessed_income(
        person,
        period,
        parameters,
        sponsor_income=sponsor_income,
        benunit_income=person.benunit.sum(person.benunit.members("net_income", period)),
    )


def _loss_relief_of_others(person, period, parameters):
    """The trading losses taken off the income of the partner or parents whose
    income is counted. An entered sponsor's income has none to add."""
    relief = loss_relief_in_net_income(person, period)
    benunit_relief = person.benunit.sum(relief)
    if replaces_definition(person, maintenance_loan_sponsor_income, period):
        sponsor_relief = 0
    else:
        total, in_sponsor_benunit = of_sponsor_benunit(person, period, benunit_relief)
        sponsor_relief = total - where(in_sponsor_benunit, relief, 0)
    return _assessed_income(
        person,
        period,
        parameters,
        sponsor_income=sponsor_relief,
        benunit_income=benunit_relief - relief,
    )


class maintenance_loan_household_income(Variable):
    value_type = float
    entity = Person
    label = "Maintenance loan assessed household income"
    documentation = (
        "Student Finance England-style household income for maintenance loan assessment. "
        "This can be set explicitly in simulations. By default, the model uses a proxy: "
        "dependent students use sponsor income from a selected older household benefit unit, "
        "plus their own benefit-unit income; otherwise the model uses benefit-unit net income before Gift Aid adjustments. "
        "The student's own pay is left out (maintenance_loan_student_own_pay), but only as far as it is more "
        "than the trading losses of the partner or parents. The law doesn't take those losses off "
        "(para 1(1)(o)(i)) and net_income does, so the pay stays in to make up for them. "
        "A student is dependent only if none of the independence tests the model can see applies "
        "(Education (Student Support) Regulations 2011 Sch 4 para 2(1)): aged under 25 on the first "
        "day of the academic year (para 2(1)(a)), not in a couple (a proxy for para 2(1)(b)), "
        "not a care leaver (para 2(1)(f)), and not a parent (a proxy for para 2(1)(j))."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2011/1986/schedule/4"

    def formula(person, period, parameters):
        income = person.benunit.sum(person.benunit.members("net_income", period))
        without_pay = _assessed_income(
            person,
            period,
            parameters,
            sponsor_income=person("maintenance_loan_sponsor_income", period),
            benunit_income=without_own_pay(person, period, income),
        )
        losses = _loss_relief_of_others(person, period, parameters)
        # The law's income is without the pay and before the losses. Never go
        # above the income with the pay in it, so nobody's loan falls.
        with_pay = _income_with_own_pay(person, period, parameters)
        before_losses = whole_pence(without_pay + losses) / 100
        return where(losses > 0, min_(with_pay, before_losses), without_pay)


def household_income_with_own_pay(person, period, parameters):
    """The assessed income with the student's own pay left in.

    Three grants read this: the Adult Dependants' Grant, the Parents' Learning
    Allowance and the Childcare Grant. Regulation 47 of the Education (Student
    Support) Regulations 2011 reduces them step by step as the income of the
    partner and other dependants rises, and stops them at a limit. The model
    tests only the limit, on this income. Without the student's pay in it, a
    working student would get a whole grant where the law gives part of one, so
    the pay stays in until the model has the reductions.

    An assessed income that is entered, or that a reform defines, is used as it
    is.
    """
    if replaces_definition(person, maintenance_loan_household_income, period):
        return person("maintenance_loan_household_income", period)
    return _income_with_own_pay(person, period, parameters)
