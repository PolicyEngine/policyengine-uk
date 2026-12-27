from policyengine_uk.model_api import *
from policyengine_uk.utils.firm_employer_ni import class_1a_percentage


class firm_exempt_benefits_employer_ni_relief(Variable):
    value_type = float
    entity = Firm
    label = "Firm employer NI not paid on exempt staff benefits"
    documentation = (
        "Memo line: firm_exempt_benefits_in_kind, floored at 0, times the "
        "Class 1A percentage, which equals the secondary Class 1 percentage "
        "(SSCBA 1992 s.10(5)) except the fixed 14.53% in 2022-23. It is the "
        "Class 1A (or secondary Class 1) the firm would pay if these "
        "benefits were taxable. The benefits are not in "
        "firm_class_1a_benefits, so the relief is already netted. It is in "
        "no total and is not support. HMRC's cost figures for these "
        "exemptions are mostly employees' income tax and cannot be used to "
        "check it."
    )
    definition_period = YEAR
    unit = GBP
    reference = [
        dict(
            title="Social Security Contributions and Benefits Act 1992 s.10",
            href="https://www.legislation.gov.uk/ukpga/1992/4/section/10",
        ),
        dict(
            title="Health and Social Care Levy (Repeal) Act 2022 Schedule paragraph 1",
            href="https://www.legislation.gov.uk/ukpga/2022/43/schedule/paragraph/1/enacted",
        ),
    ]

    def formula(firm, period, parameters):
        rate = class_1a_percentage(parameters(period))
        return rate * max_(firm("firm_exempt_benefits_in_kind", period), 0)
