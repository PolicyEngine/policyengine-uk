from policyengine_uk.model_api import *
from policyengine_uk.utils.uc_suspension import earnings_with_floor


class uc_individual_earned_income(Variable):
    value_type = float
    entity = Person
    label = "Universal Credit earned income of the person"
    documentation = (
        "The person's earned income for Universal Credit before the work "
        "allowance: their earnings less their own pension contributions, "
        "income tax and National Insurance, or the amount the minimum income "
        "floor treats them as having in periods when it applies. The benefit "
        "unit calculation uses an entry throughout 2020-21 and 2021-22, "
        "except where a nonzero trade result establishes a binding floor "
        "and the entry matches it to the penny. Then actual earnings count "
        "during the suspension, all of 2020-21 and through August 2021."
    )
    definition_period = YEAR
    unit = GBP
    reference = [
        dict(
            title="Universal Credit Regulations 2013 reg. 55(5)",
            href="https://www.legislation.gov.uk/uksi/2013/376/regulation/55",
        ),
        dict(
            title="Universal Credit Regulations 2013 reg. 57(2)",
            href="https://www.legislation.gov.uk/uksi/2013/376/regulation/57",
        ),
        dict(
            title="Universal Credit Regulations 2013 reg. 62(2) and (3)",
            href="https://www.legislation.gov.uk/uksi/2013/376/regulation/62",
        ),
    ]

    def formula(person, period, parameters):
        earned_income = person("uc_individual_earned_income_before_mif", period)
        # Reg. 62 compares earned income, after the deductions, with the
        # net threshold. A single claimant below their threshold is treated
        # as having the threshold (reg. 62(2)). A member of a couple is
        # treated as having it only while the couple's combined earned
        # income is also below the couple threshold, less any amount by
        # which it and the partner's earned income would exceed that
        # threshold (reg. 62(3)). The couple threshold is the sum of the
        # joint claimants' individual thresholds (reg. 90(3)(a)); for a
        # single claimant it is their own, and reg. 62(3) reduces to
        # reg. 62(2). Partners' earned income is their actual earned income:
        # when both are below their thresholds each is treated as having
        # their own, whichever partner's floor is applied first. A claim has
        # at most two claimants, and is_uc_claimant flags at most two; where
        # inputs flag more, the two eldest are the couple
        # (is_uc_assessed_claimant).
        return earnings_with_floor(person, period, earned_income)
