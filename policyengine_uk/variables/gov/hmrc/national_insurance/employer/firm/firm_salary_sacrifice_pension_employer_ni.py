from policyengine_uk.model_api import *
from policyengine_uk.utils.firm_employer_ni import (
    salary_sacrifice_pension_ni_excess,
)


class firm_salary_sacrifice_pension_employer_ni(Variable):
    value_type = float
    entity = Firm
    label = "Firm employer NI on salary sacrifice pension contributions above the limit"
    documentation = (
        "Memo line: the secondary percentage times "
        "firm_salary_sacrifice_pension_ni_excess, from 2029-30. It is "
        "already inside firm_employer_ni_before_allowance, so it is in no "
        "total; do not add it to one. The household counterpart is "
        "salary_sacrifice_pension_ni_employer."
    )
    definition_period = YEAR
    unit = GBP
    reference = [
        dict(
            title="National Insurance Contributions (Employer Pensions Contributions) Act 2026 s.1",
            href="https://www.legislation.gov.uk/ukpga/2026/15/section/1/enacted",
        ),
    ]

    def formula(firm, period, parameters):
        p = parameters(period)
        rate = p.gov.hmrc.national_insurance.class_1.employer_scale.components[1].rate
        return rate * salary_sacrifice_pension_ni_excess(firm, period, p)
