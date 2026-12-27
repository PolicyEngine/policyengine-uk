from policyengine_uk.model_api import *
from policyengine_uk.utils.firm_employer_ni import (
    secondary_class_1,
)


class firm_employer_ni_before_allowance(Variable):
    value_type = float
    entity = Firm
    label = "Firm employer National Insurance before the Employment Allowance"
    documentation = (
        "Secondary Class 1 contributions on the firm's employees: the "
        "secondary percentage on earnings above the secondary threshold, "
        "less the earnings zero-rated for earners under 21 "
        "(firm_under_21_zero_rated_earnings), relevant apprentices under 25 "
        "(firm_apprentice_zero_rated_earnings), veterans and any others "
        "supplied together (firm_zero_rated_class_1_earnings) and freeport "
        "or investment zone employees "
        "(firm_special_tax_site_zero_rated_earnings), floored at zero, plus "
        "from 2029-30 the salary sacrifice pension contributions above the "
        "limit (firm_salary_sacrifice_pension_ni_excess), before the "
        "Employment Allowance. Computed at firm level from "
        "aggregate earnings, as the model has no links between firms and "
        "the people they employ."
    )
    definition_period = YEAR
    unit = GBP
    reference = [
        dict(
            title="Social Security Contributions and Benefits Act 1992 s.9",
            href="https://www.legislation.gov.uk/ukpga/1992/4/section/9",
        ),
        dict(
            title="Social Security Contributions and Benefits Act 1992 s.9A",
            href="https://www.legislation.gov.uk/ukpga/1992/4/section/9A",
        ),
        dict(
            title="Social Security Contributions and Benefits Act 1992 s.9B",
            href="https://www.legislation.gov.uk/ukpga/1992/4/section/9B",
        ),
        dict(
            title="National Insurance Contributions Act 2022 s.1",
            href="https://www.legislation.gov.uk/ukpga/2022/9/section/1",
        ),
        dict(
            title="National Insurance Contributions (Employer Pensions Contributions) Act 2026 s.1",
            href="https://www.legislation.gov.uk/ukpga/2026/15/section/1/enacted",
        ),
    ]

    def formula(firm, period, parameters):
        above_threshold = firm(
            "firm_class_1_earnings_above_secondary_threshold", period
        )
        return secondary_class_1(firm, period, above_threshold, parameters(period))
