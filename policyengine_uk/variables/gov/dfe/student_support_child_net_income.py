from policyengine_uk.model_api import *
from policyengine_uk.utils.single_precision import exact_amount
from policyengine_uk.variables.gov.dwp.pension_credit.pension_credit_earnings_income_tax import (
    PRE_CHARGE_TAX,
    person_variable_with_inputs,
)

# The income the model holds for a person before tax. Every income that Income
# Tax charges is in it, so no tax comes off for income left out.
INCOME = [
    "market_income",
    "rent_from_boarders_and_lodgers",
    "lump_sum_income",
    "benefits_in_kind",
    "statutory_sick_pay",
    "statutory_maternity_pay",
    "statutory_paternity_pay",
    "social_security_income",
    # Nil unless a reform pays it.
    "basic_income",
]

# Regulation 42(2)(a): benefits paid because of a disability or incapacity.
INCAPACITY_BENEFITS = ["incapacity_benefit", "esa_contrib_reported"]
DISREGARDED = INCAPACITY_BENEFITS + ["statutory_sick_pay"]


def tax_and_national_insurance(person, period):
    return exact_amount(person(PRE_CHARGE_TAX, period)) + exact_amount(
        person("national_insurance", period)
    )


class student_support_child_net_income(Variable):
    value_type = float
    entity = Person
    label = "Dependent child's net income for student support"
    documentation = (
        "A dependent child's income from all sources less the Income Tax and "
        "National Insurance on it, as the grants for a student's dependants "
        "count it. Income that a tax allowance or exemption covers counts. "
        "Incapacity Benefit, contributory Employment and Support Allowance "
        "and statutory sick pay do not count, and nor does the tax they add: "
        "the tax taken off is what the child would pay without them. "
        "lump_sum_income counts, so enter there only what is income, not "
        "capital such as an inheritance. Maintenance paid to the student for "
        "the child is not included. The model leaves out benefits that it "
        "holds as untaxed or pays to a whole family. It is zero for anyone "
        "who is not a dependent child."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2011/1986/regulation/42"

    def formula(person, period, parameters):
        is_child = person("is_dependent_child_for_student_support", period)

        def total(variables):
            return sum(exact_amount(person(name, period)) for name in variables)

        tax = exact_amount(person("income_tax", period)) + exact_amount(
            person("national_insurance", period)
        )
        # Regulation 42(2) takes off the tax payable on the income that
        # counts. Work out the tax again without the disregarded benefits. A
        # child who pays no tax needs no second calculation.
        receives_disregarded = np.logical_or.reduce(
            [person(name, period) != 0 for name in DISREGARDED]
        )
        recalculate = is_child & receives_disregarded & (tax > 0)
        if recalculate.any():
            # Take the benefits out of the taxed total, not out of the
            # simulation: a benefit they overlap with, such as Carer's
            # Allowance, would otherwise be paid and taxed in their place.
            taxed_benefits = person("social_security_income", period)
            sick_pay = person("statutory_sick_pay", period)
            without = person_variable_with_inputs(
                person.simulation,
                period,
                {
                    "social_security_income": where(
                        recalculate,
                        exact_amount(taxed_benefits) - total(INCAPACITY_BENEFITS),
                        taxed_benefits,
                    ),
                    "statutory_sick_pay": where(recalculate, 0, sick_pay),
                },
                tax_and_national_insurance,
            )
            added = tax_and_national_insurance(person, period) - without
            tax = where(recalculate, tax - added, tax)
        net_income = total(INCOME) - total(DISREGARDED) - tax
        return where(is_child, max_(0, net_income), 0)
