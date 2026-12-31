from policyengine_uk.model_api import *


class uc_benefit_cap_grace_period_months(Variable):
    value_type = int
    entity = BenUnit
    label = "Months of the year in a Universal Credit benefit cap grace period"
    documentation = (
        "The number of this year's Universal Credit assessment periods that "
        "fall in a benefit cap grace period, counting one in which the "
        "period begins or ends (UC Regs 2013 reg. 82(1)(b)). A grace period "
        "lasts nine months. For an existing claimant it starts on the first "
        "day of the assessment period in which earnings (combined for a "
        "couple) fall below the threshold. For a new claim it starts on "
        "the day after paid work ends, before entitlement begins. Use the "
        "most recent qualifying start. In each of the twelve months "
        "before that, earnings must have reached the threshold (reg. 82(2) "
        "and (3)). The model does not hold monthly earnings, so it does not "
        "test this. The model knows how many months are covered but not "
        "which ones. It spreads the grace months evenly across the year, "
        "so the cap reduction can be wrong if the award varies by month. "
        "The formula counts no more than nine months: a new grace period "
        "needs twelve months of earnings that lift the cap themselves. The "
        "months count only in the year they are entered for."
    )
    definition_period = YEAR
    unit = "month"
    default_value = 0
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/82",
        "https://www.legislation.gov.uk/nisr/2016/216/regulation/82",
    )

    def formula(benunit, period, parameters):
        # Core YAML simulations do not use the UK one-year input handler.
        return benunit.empty_array()
