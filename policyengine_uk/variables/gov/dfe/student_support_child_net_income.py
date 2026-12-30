from policyengine_uk.model_api import *
from policyengine_uk.utils.single_precision import exact_amount
from policyengine_uk.utils.supplied_inputs import is_supplied_input
from policyengine_uk.variables.gov.dwp.pension_credit.pension_credit_earnings_income_tax import (
    PRE_CHARGE_TAX,
    person_variable_with_inputs,
)

# Regulation 42(2) counts "income from all sources". Each entry is one source,
# before tax. Money paid out, such as maintenance_expenses, and a loss from
# another source, such as trading_loss, are not income, and the regulation
# takes only tax and contributions off.
COUNTED_INCOME = [
    "employment_income",
    "benefits_in_kind",
    "statutory_maternity_pay",
    "statutory_paternity_pay",
    "self_employment_income",
    "savings_interest_income",
    "other_investment_income",
    "tax_free_savings_income",
    "individual_savings_account_dividend_income",
    "dividend_income",
    "miscellaneous_income",
    "property_income_after_finance_costs",
    "sublet_income",
    "rent_from_boarders_and_lodgers",
    "private_pension_income",
    "private_transfer_income",
    "maintenance_income",
    "spousal_maintenance_income",
    "lump_sum_income",
    # The whole receipt, since the tax on its taxable share comes off.
    "carried_interest_taxed_as_income",
    # Nil unless a reform pays it.
    "basic_income",
]

# Regulation 42(2)(a) leaves out benefits paid because of a disability or
# incapacity: these two, which social_security_income includes, and statutory
# sick pay.
INCAPACITY_BENEFITS = ["incapacity_benefit", "esa_contrib_reported"]

# Class 3 contributions are voluntary, so they are not payable on any income.
CONTRIBUTIONS = ["ni_class_1_employee", "ni_class_2", "ni_class_4"]

# The amounts between a child's incomes and the liabilities. A child's tax with
# and without some income is worked out from the incomes, not from an entered
# amount in between, which would hide the change. An entered allowance stays.
AMOUNTS_IN_BETWEEN = [
    "employment_benefits",
    "taxable_employment_income",
    "taxable_social_security_income",
    "net_income_before_trade_loss_relief",
    "trade_loss_relief_against_general_income",
    "trade_loss_relief_against_savings_and_dividends",
    "net_income",
    "adjusted_net_income",
    "net_pay_pension_relief",
    "pension_contributions_relief",
    "received_allowances_earned_income",
    "received_allowances_savings_income",
    "received_allowances_dividend_income",
    "non_savings_income_after_allowances",
    "non_savings_taxable_income",
    "earned_taxable_income",
    "taxable_property_income_after_allowances",
    "savings_starter_rate_income",
    "basic_rate_savings_income_pre_starter",
    "basic_rate_savings_income",
    "higher_rate_savings_income",
    "add_rate_savings_income",
    "ni_class_1_income",
    "ni_class_4_maximum",
]

# Step 7 charges are not tax on the person's income: they recover Child Benefit
# or a winter fuel payment, or tax pension saving above the annual allowance.
CHARGES = ["income_tax_charges", "winter_fuel_payment_charge"]


def exact_total(person, period, variables):
    return sum(exact_amount(person(name, period)) for name in variables)


def tax_and_contributions(person, period):
    """Income Tax without the charges, and National Insurance without Class 3."""
    tax = exact_amount(person("income_tax_pre_charges", period)) - exact_amount(
        person("income_tax_reductions", period)
    )
    return np.array([tax, exact_total(person, period, CONTRIBUTIONS)])


class student_support_child_net_income(Variable):
    value_type = float
    entity = Person
    label = "Dependent child's net income for student support"
    documentation = (
        "A dependent child's income from all sources less the Income Tax and "
        "National Insurance payable on it, as the grants for a student's "
        "dependants count it. Income that a tax allowance or exemption covers "
        "counts. Incapacity Benefit, contributory Employment and Support "
        "Allowance and statutory sick pay do not count, and nor does the tax "
        "they add: the tax taken off is what the child would pay without "
        "them. Voluntary Class 3 contributions, maintenance the child pays "
        "and trading losses do not come off, and nor do the Income Tax "
        "charges that recover Child Benefit or tax pension savings above the "
        "annual allowance. Where income_tax or "
        "national_insurance is entered, the entered amount comes off, less "
        "the part of it that the model works out for those charges or "
        "contributions, or for income that does not "
        "count. An entered amount in between, such as taxable_employment_income "
        "or ni_class_1_income, does not change that part. If income_tax or "
        "national_insurance is entered for one person, enter it for every "
        "child, because a missing entry counts as zero. An entered "
        "national_insurance includes any ni_class_3. "
        "lump_sum_income counts, so enter there only what is income, not "
        "capital such as an inheritance. Maintenance paid to the student for "
        "the child is not included. The model leaves out benefits that it "
        "holds as untaxed or pays to a whole family. It is zero for anyone "
        "who is not a dependent child."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2011/1986/regulation/42"

    def formula_2015_01_01(person, period, parameters):
        is_child = person("is_dependent_child_for_student_support", period)
        taxed_benefits = person("social_security_income", period)
        counted_benefits = max_(
            0,
            exact_amount(taxed_benefits)
            - exact_total(person, period, INCAPACITY_BENEFITS),
        )
        income = counted_benefits + sum(
            max_(0, exact_amount(person(name, period))) for name in COUNTED_INCOME
        )

        # The liabilities, worked out or entered, and the part of each that is
        # not payable on counted income.
        tax = person("income_tax", period)
        if is_supplied_input(
            person, "is_dependent_child_for_student_support", period, is_child
        ) and not is_supplied_input(person, "income_tax", period, tax):
            # Reg 42(2). The general couple proxy can give the child a
            # spouse's tax reduction. Keep entered tax liabilities intact.
            displaced = (
                is_child
                & person("is_claimant_or_partner", period)
                & ~person("student_support_is_claimant_or_partner", period)
            )
            tax = tax + displaced * person("marriage_allowance_tax_reduction", period)
        liable = np.array(
            [
                exact_amount(tax),
                exact_amount(person("national_insurance", period)),
            ]
        )
        not_on_counted_income = np.array(
            [
                exact_total(person, period, CHARGES),
                exact_amount(person("ni_class_3", period)),
            ]
        )
        # What the child is taxed on, or pays National Insurance on, that does
        # not count. From 2029-30 National Insurance is due on some pay given
        # up for pension contributions, which the child does not receive.
        uncounted = {
            "social_security_income": counted_benefits,
            "statutory_sick_pay": 0,
            "salary_sacrifice_pension_ni_excess": 0,
        }
        recalculate = (
            is_child
            & np.logical_or.reduce(
                [
                    person(name, period) != 0
                    for name in INCAPACITY_BENEFITS
                    + ["statutory_sick_pay", "salary_sacrifice_pension_ni_excess"]
                ]
            )
            & (liable > 0).any(axis=0)
        )
        if recalculate.any():
            # Work both liabilities out with and without that income, whatever
            # is entered for them or for an amount in between. Take the benefits out of the taxed total,
            # not out of the simulation: a benefit they overlap with, such as
            # Carer's Allowance, would otherwise be paid and taxed instead.
            results = (
                "income_tax",
                PRE_CHARGE_TAX,
                "income_tax_pre_charges",
                "income_tax_reductions",
                *parameters(period).gov.hmrc.income_tax.step_5_tax_components,
                "national_insurance",
                "ni_class_1_employee_primary",
                "ni_class_1_employee_additional",
                *CONTRIBUTIONS,
                *AMOUNTS_IN_BETWEEN,
            )
            without = {
                name: where(recalculate, amount, person(name, period))
                for name, amount in uncounted.items()
            }
            added = person_variable_with_inputs(
                person.simulation,
                period,
                {},
                tax_and_contributions,
                recalculate=results,
            ) - person_variable_with_inputs(
                person.simulation,
                period,
                without,
                tax_and_contributions,
                recalculate=results,
            )
            not_on_counted_income = not_on_counted_income + recalculate * added
        # Never below nil, nor more than is worked out or entered.
        liable = max_(0, liable)
        payable = min_(liable, max_(0, liable - not_on_counted_income))
        return where(is_child, max_(0, income - payable.sum(axis=0)), 0)
