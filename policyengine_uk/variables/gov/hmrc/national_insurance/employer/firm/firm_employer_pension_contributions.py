from policyengine_uk.model_api import *


class firm_employer_pension_contributions(Variable):
    value_type = float
    entity = Firm
    label = "Firm employer contributions to registered pension schemes"
    documentation = (
        "What the firm actually pays into registered pension schemes for its "
        "employees, leaving out contributions made through salary sacrifice "
        "(firm_salary_sacrifice_pension_contributions). They are not Class 1 "
        "earnings (SI 2001/1004 Schedule 3 Part VI para 2(a)) and are "
        "outside firm_paybill. An amount supplied: nothing in a total reads "
        "it, and only the memo line firm_employer_ni_pension_relief uses it. "
        "It is not the legal minimum, firm_auto_enrolment_employer_contribution, "
        "and the two are never added together. Defaults to 0."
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
            title="Income Tax (Earnings and Pensions) Act 2003 s.308",
            href="https://www.legislation.gov.uk/ukpga/2003/1/section/308",
        ),
    ]
