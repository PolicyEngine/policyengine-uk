from policyengine_uk.model_api import *


class employment_income_tax_paid(Variable):
    value_type = float
    entity = Person
    label = "Income tax paid through employment payroll"
    documentation = (
        "The person's income tax paid in respect of employment through "
        "deductions from the same employment's earnings. Supply the total "
        "for the assessment periods represented by the model year, including "
        "tax on the employer statutory pay included in the model's payroll. "
        "Exclude tax collected through payroll for other income, separate "
        "tax payments and later refunds. Supply zero when no tax was paid "
        "through payroll. The default of -1 indicates a missing report. "
        "The means tests use their own annual tax estimates where the report "
        "is missing or cannot identify the tax on the relevant income. "
        "The estimate assumes no payroll collection of Gift Aid tax. "
        "Enter the whole year's actual employment tax, including any "
        "allowance withdrawal collected for part or all of the year. "
        "A report applies to its own year only. Years projected from a "
        "dataset use the estimate. "
        "A tax reform does not update a payroll report. If the report still "
        "qualifies, the means tests keep deducting the amount you supplied. "
        "To model a change in payroll deductions, supply the revised amount "
        "or omit the report to use the model's estimate."
    )
    definition_period = YEAR
    unit = GBP
    default_value = -1
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/55",
        "https://www.legislation.gov.uk/nisr/2016/216/regulation/55",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/36",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/36",
        "https://www.legislation.gov.uk/uksi/1987/1967/regulation/36",
    )

    def formula(person, period):
        # A year with no observation must not inherit another year's payroll.
        return -1
