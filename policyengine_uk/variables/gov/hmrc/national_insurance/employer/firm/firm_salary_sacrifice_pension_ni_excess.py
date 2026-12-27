from policyengine_uk.model_api import *


class firm_salary_sacrifice_pension_ni_excess(Variable):
    value_type = float
    entity = Firm
    label = "Firm salary sacrifice pension contributions above the NICs limit"
    documentation = (
        "The sum over the firm's employees of each one's pension "
        "contributions made through salary sacrifice (optional remuneration "
        "arrangements) above the contributions limit for the tax year, "
        "£2,000 from 2029-30. From then this amount is treated as Class 1 "
        "earnings (SSCBA 1992 s.4(6A) to (6E), inserted by the National "
        "Insurance Contributions (Employer Pensions Contributions) Act 2026), "
        "and secondary_class_1 charges it at the secondary percentage on top "
        "of the base, so it counts in firm_employer_ni_before_allowance and "
        "the Employment Allowance can be set against it. Read only while "
        "gov.hmrc.national_insurance.salary_sacrifice_pension_cap is finite. "
        "The Act requires regulations to apply the limit; at December 2026 "
        "none had been made. An amount supplied, not a computed rule: the "
        "firm works out each employee's excess, so a reform to the limit "
        "does not change it. It is charged as the top slice of pay, which "
        "overstates the charge for an employee whose pay with the excess is "
        "below the secondary threshold or in a 0% band. Leave it out of a "
        "supplied firm_class_1_earnings_above_secondary_threshold. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = [
        dict(
            title="National Insurance Contributions (Employer Pensions Contributions) Act 2026 s.1",
            href="https://www.legislation.gov.uk/ukpga/2026/15/section/1/enacted",
        ),
        dict(
            title="HMRC policy paper: Salary sacrifice reform for pension contributions",
            href="https://www.gov.uk/government/publications/salary-sacrifice-reform-for-pension-contributions-effective-from-6-april-2029/salary-sacrifice-reform-for-pension-contributions",
        ),
    ]
