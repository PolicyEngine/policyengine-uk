from policyengine_uk.model_api import *


class firm_salary_sacrifice_pension_contributions(Variable):
    value_type = float
    entity = Firm
    label = "Firm pension contributions made through salary sacrifice"
    documentation = (
        "Employer contributions to registered pension schemes that the firm "
        "pays in place of pay its employees give up (optional remuneration "
        "arrangements), in total. Like other employer contributions they are "
        "not Class 1 earnings (SI 2001/1004 Schedule 3 Part VI para 2(a)), "
        "up to the limit from 2029-30 "
        "(firm_salary_sacrifice_pension_ni_excess holds the amount above it). "
        "They are outside firm_paybill. An amount supplied: nothing in a "
        "total reads it, and only the memo line "
        "firm_employer_ni_pension_relief uses it. Never add it to "
        "firm_auto_enrolment_employer_contribution. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = [
        dict(
            title="Social Security (Contributions) Regulations 2001 Schedule 3 Part VI para 2",
            href="https://www.legislation.gov.uk/uksi/2001/1004/schedule/3/part/VI",
        ),
        dict(
            title="National Insurance Contributions (Employer Pensions Contributions) Act 2026 s.1",
            href="https://www.legislation.gov.uk/ukpga/2026/15/section/1/enacted",
        ),
    ]
