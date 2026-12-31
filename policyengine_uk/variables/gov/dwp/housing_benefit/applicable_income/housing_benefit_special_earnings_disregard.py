from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.housing_benefit._esa_components import (
    has_disability_premium,
    main_phase_weeks,
)


class housing_benefit_special_earnings_disregard(Variable):
    value_type = float
    entity = BenUnit
    definition_period = YEAR
    unit = GBP
    label = "Housing Benefit selected standard earnings disregard"
    documentation = (
        "Standard disregard selected before the additional/accommodation "
        "amounts: lone-parent precedence, otherwise the special amount for "
        "a qualifying family, otherwise the ordinary couple/single amount. "
        "It is a replacement, not £20 added to £5 or £10, and it is capped at "
        "the claimant's and partner's net earnings. This is the amount before "
        "permitted work: where housing_benefit_permitted_work_disregard is "
        "above zero, housing_benefit_applied_standard_earnings_disregard uses that "
        "amount in place of this one, keeping this amount only for a lone "
        "parent for whom it is higher (SI 2006/213 Sch 4 para 10A(2), SI "
        "2006/214 Sch 4 para 5A(2), SR 2006/405 Sch 5 para 10A(2) and SR "
        "2006/406 Sch 5 para 5A(2))."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/4",
        "https://www.legislation.gov.uk/uksi/2006/214/schedule/4",
        "https://www.legislation.gov.uk/nisr/2006/405/schedule/5",
        "https://www.legislation.gov.uk/nisr/2006/406/schedule/5",
    )

    def formula(benunit, period, parameters):
        p = parameters(period).gov.dwp.housing_benefit.means_test.income_disregard
        weekly = select(
            [
                benunit("is_housing_benefit_lone_parent", period),
                benunit("housing_benefit_special_earnings_disregard_eligible", period),
                benunit("is_couple", period),
            ],
            [p.lone_parent, p.special, p.couple],
            default=p.single,
        )
        annual = weekly * WEEKS_IN_YEAR
        if period.start.year >= 2015:
            support, work = main_phase_weeks(benunit, period)
            weeks = benunit.max(support + work)
            # Before the group decision, keep the ordinary amount unless
            # another route already gives the full year's disregard.
            partial = (
                (weeks > 0)
                & (weeks < WEEKS_IN_YEAR)
                & ~benunit("housing_benefit_pension_age_regulations_apply", period)
                & ~benunit("is_housing_benefit_lone_parent", period)
                & ~has_disability_premium(benunit, period)
                & (benunit("severe_disability_premium", period) == 0)
                & (benunit("housing_benefit_severe_disability_premium", period) == 0)
            )
            ordinary = where(benunit("is_couple", period), p.couple, p.single)
            annual = annual - where(
                partial, (weekly - ordinary) * (WEEKS_IN_YEAR - weeks), 0
            )
        return min_(annual, benunit("housing_benefit_net_earnings", period))
