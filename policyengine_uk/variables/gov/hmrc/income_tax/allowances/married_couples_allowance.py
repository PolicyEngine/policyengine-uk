from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.hmrc.income_tax.allowances.personal_allowance import (
    age_related_allowance_and_reduction,
)


class married_couples_allowance(Variable):
    value_type = float
    entity = Person
    label = "Married Couple’s Allowance for the year"
    definition_period = YEAR
    unit = GBP

    documentation = (
        "The amount on which the Step 6 tax reduction for an eligible "
        "primary claim is calculated. The income taper applies before any "
        "first-year apportionment. In 2015–16 the age-related Personal "
        "Allowance tapers first. Supply a cash amount directly to reflect "
        "a claim or transfer under ITA 2007 ss. 47–53."
    )
    reference = [
        "https://www.legislation.gov.uk/ukpga/2007/3/section/45",
        "https://www.legislation.gov.uk/ukpga/2007/3/section/46",
        "https://www.legislation.gov.uk/ukpga/2007/3/section/54",
    ]

    def formula_2015(person, period, parameters):
        allowances = parameters(period).gov.hmrc.income_tax.allowances
        p = allowances.married_couples_allowance
        months = person("married_couples_allowance_qualifying_months", period)
        income = person("adjusted_net_income", period)
        reduction = p.taper_rate * max_(0, income - p.taper_threshold)
        if period.start.year == 2015:
            # Sections 45 and 46 subtract the reduction already applied under
            # s. 37. Finance Act 2015 s. 5 removes this rule from 2016–17.
            pa = allowances.personal_allowance
            _, age_reduction = age_related_allowance_and_reduction(
                person, period, pa.age_related, pa.amount, income
            )
            reduction = max_(0, reduction - age_reduction)
        allowance = max_(p.minimum, p.maximum - reduction)
        return allowance * (clip(months, 0, 12) / 12)
