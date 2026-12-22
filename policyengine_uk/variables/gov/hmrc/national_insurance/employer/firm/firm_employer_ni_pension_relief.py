from policyengine_uk.model_api import *
from policyengine_uk.utils.firm_employer_ni import (
    salary_sacrifice_pension_ni_excess,
)


class firm_employer_ni_pension_relief(Variable):
    value_type = float
    entity = Firm
    label = "Firm employer NI not paid on pension contributions"
    documentation = (
        "Memo line, an upper bound: the secondary percentage times the "
        "firm's employer pension contributions "
        "(firm_employer_pension_contributions) plus its salary sacrifice "
        "contributions (firm_salary_sacrifice_pension_contributions), less "
        "the salary sacrifice above the limit that is charged from 2029-30 "
        "(firm_salary_sacrifice_pension_ni_excess), floored at 0. Each "
        "input counts as 0 if negative. It is the employer National "
        "Insurance the firm would pay if these contributions were pay above "
        "the secondary threshold; it overstates where that pay would fall "
        "below the threshold or in a 0% band. firm_paybill already leaves "
        "the contributions out, so the relief is already netted in the "
        "employer National Insurance base. It is in no total and is not "
        "support."
    )
    definition_period = YEAR
    unit = GBP
    reference = [
        dict(
            title="Social Security (Contributions) Regulations 2001 Schedule 3 Part VI para 2",
            href="https://www.legislation.gov.uk/uksi/2001/1004/schedule/3/part/VI",
        ),
        dict(
            title="Social Security Contributions and Benefits Act 1992 s.9",
            href="https://www.legislation.gov.uk/ukpga/1992/4/section/9",
        ),
    ]

    def formula(firm, period, parameters):
        p = parameters(period)
        rate = p.gov.hmrc.national_insurance.class_1.employer_scale.components[1].rate
        employer = max_(firm("firm_employer_pension_contributions", period), 0)
        sacrifice = max_(firm("firm_salary_sacrifice_pension_contributions", period), 0)
        charged = salary_sacrifice_pension_ni_excess(firm, period, p)
        return rate * max_(employer + sacrifice - charged, 0)
