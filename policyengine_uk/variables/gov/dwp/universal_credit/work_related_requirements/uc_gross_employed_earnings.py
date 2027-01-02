from policyengine_uk.model_api import *
from policyengine_uk.utils.single_precision import exact_amount


class uc_gross_employed_earnings(Variable):
    value_type = float
    entity = Person
    label = "Gross employed earnings for the Universal Credit administrative earnings threshold"
    documentation = (
        "The person's employed earnings before income tax, National Insurance "
        "and pension contributions: pay, and statutory sick, maternity and "
        "paternity pay, less allowable employment expenses and Payroll Giving "
        "donations. Self-employed earnings and miscellaneous income are not "
        "employed earnings, and nor is income the minimum income floor treats "
        "a person as having."
    )
    definition_period = YEAR
    unit = GBP
    reference = [
        dict(
            title="Universal Credit Regulations 2013 reg. 99(6) and (6A)",
            href="https://www.legislation.gov.uk/uksi/2013/376/regulation/99",
        ),
        dict(
            title="Universal Credit Regulations 2013 reg. 55",
            href="https://www.legislation.gov.uk/uksi/2013/376/regulation/55",
        ),
        dict(
            title="Universal Credit Regulations 2013 reg. 90(6)",
            href="https://www.legislation.gov.uk/uksi/2013/376/regulation/90",
        ),
    ]

    def formula(person, period, parameters):
        # Reg. 90(6)(a) takes earned income "before any deduction for income
        # tax, national insurance contributions or relievable pension
        # contributions". Payroll Giving is not on that list, so it still
        # comes off (reg. 55(5)(c)), as do allowable expenses (reg. 55(3)(a)).
        # Each part goes back to the pence it was entered in before the sum, so
        # that storing the parts cannot move the total by a penny.
        earnings = sum(
            exact_amount(person(name, period))
            for name in (
                "employment_income",
                "statutory_sick_pay",
                "statutory_maternity_pay_received",
                "statutory_paternity_pay_received",
            )
        )
        # The zero floor below already limits a carried gift to earnings.
        # Using the stored capped deduction here could leave a fraction of
        # a penny when it rounds down from the exact sum above.
        deductions = sum(
            exact_amount(person(name, period))
            for name in ("employment_expenses", "payroll_giving")
        )
        return max_(0, earnings - deductions)
