from policyengine_uk.model_api import *


class housing_benefit_benefit_cap_grace_period_weeks(Variable):
    value_type = int
    entity = BenUnit
    label = "Weeks of the year in a Housing Benefit benefit cap grace period"
    documentation = (
        "The number of this year's weeks in which the benefit cap does not "
        "apply to Housing Benefit because the claimant or partner has "
        "recently stopped work (HB Regs 2006 reg. 75E(1) and (3)). The "
        "period is 39 weeks from the day after their last day of work. In at "
        "least 50 of the 52 weeks before that last day they must have been "
        "in work and not entitled to income support, jobseeker's allowance "
        "or employment and support allowance (reg. 75E(4) and (5)). The "
        "model does not hold a work history, so it does not test this. The "
        "claimant and the partner can each have a period, so a couple's "
        "weeks can come to more than 39: count a week that falls in both "
        "once. The model knows how many weeks are covered but not which "
        "ones. It spreads the grace weeks evenly across the year, so the "
        "cap reduction can be wrong if the award varies by week. In "
        "Northern Ireland in 2016-17, where the cap started on 31 May 2016, "
        "enter only the weeks from that day on. Leave out weeks in which "
        "income-related ESA with the support component lifts the cap: in "
        "2026-27, the first 13 in Great Britain and the first 26 in Northern "
        "Ireland. The "
        "weeks count only in the year they are entered for. For Universal "
        "Credit use uc_benefit_cap_grace_period_months instead. Its nine "
        "months start on the first day of the assessment period in which "
        "earnings fall below the threshold for an existing claimant, or "
        "the day after paid work ends for a new claim (UC reg. 82(2))."
    )
    definition_period = YEAR
    unit = "week"
    default_value = 0
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/75E",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/73E",
    )

    def formula(benunit, period, parameters):
        # Core YAML simulations do not use the UK one-year input handler.
        return benunit.empty_array()
