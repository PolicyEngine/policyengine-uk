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
        "A report applies to its own year only. Years projected from a "
        "dataset use the estimate. "
        "The London Council Tax Reduction exempt work test assumes pay and "
        "withholding spread evenly over the year. For a particular week, "
        "enter 52 times that week's withholding here and 52 times its pay "
        "as employment income. Omit the report to use the annual estimate. "
        "Merton, Kingston, Newham and Westminster retain estimated tax for "
        "both partners if either receives contributory ESA or National "
        "Insurance credits for incapacity or limited capability for work. "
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
