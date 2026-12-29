from policyengine_uk.model_api import *


class is_gainfully_employed_for_carers_allowance(Variable):
    value_type = bool
    entity = Person
    label = "gainfully employed for Carer's Allowance"
    documentation = (
        "Whether the person's weekly net earnings exceed the Carer's Allowance "
        "earnings limit, so that they are treated as gainfully employed and "
        "are not entitled to the allowance, except where the Budget 2026 earnings "
        "taper applies (England and Wales): there the allowance tapers away "
        "instead of stopping. The regulation tests the earnings "
        "of the preceding week. The model divides net pay for the year by 52, "
        "and net trading profit by the days in the tax year, times 7. It adds "
        "the two and then disregards a fraction of a penny, as regulation 5 of "
        "the Computation of Earnings Regulations requires when that favours "
        "the claimant. An annual net amount that is entered, or that a reform "
        "works out in its own way, has no split between pay and profit, so "
        "all of it is divided by 52. "
        "carers_allowance_weekly_earnings_above_limit does this calculation."
    )
    definition_period = YEAR
    reference = [
        dict(
            title="Social Security Contributions and Benefits Act 1992 s. 70(1)(b)",
            href="https://www.legislation.gov.uk/ukpga/1992/4/section/70",
        ),
        dict(
            title="The Social Security (Invalid Care Allowance) Regulations 1976 reg. 8(1)",
            href="https://www.legislation.gov.uk/uksi/1976/409/regulation/8",
        ),
        dict(
            title="Social Security Benefit (Computation of Earnings) Regulations 1996 reg. 5",
            href="https://www.legislation.gov.uk/uksi/1996/2745/regulation/5",
        ),
        dict(
            title="Social Security Benefit (Computation of Earnings) Regulations 1996 reg. 8",
            href="https://www.legislation.gov.uk/uksi/1996/2745/regulation/8",
        ),
        dict(
            title="Social Security Benefit (Computation of Earnings) Regulations 1996 reg. 11",
            href="https://www.legislation.gov.uk/uksi/1996/2745/regulation/11",
        ),
    ]

    def formula(person, period, parameters):
        return person("carers_allowance_weekly_earnings_above_limit", period) > 0
