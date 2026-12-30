from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp._tax_credit_periods import (
    parent_days,
    worker_days,
)
from policyengine_uk.utils.working_hours import reaches_joint_hours
from policyengine_uk.variables.gov.dwp._tax_credit_rates import element_for_year


class WTC_worker_element(Variable):
    value_type = float
    entity = BenUnit
    label = "Working Tax Credit worker element"
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2002/2005/regulation/10",
        "https://www.legislation.gov.uk/uksi/2002/2005/regulation/20",
    )
    unit = GBP
    defined_for = "is_WTC_eligible"

    def formula(benunit, period, parameters):
        WTC = parameters(period).gov.dwp.tax_credits.working_tax_credit
        person = benunit.members
        claimant = person("is_claimant_or_partner", period)
        hours = person("weekly_hours", period)
        individually_qualifies = benunit.any(
            claimant & (hours >= WTC.min_hours.default)
        )
        jointly_qualifies = (
            benunit("is_couple", period)
            & benunit(
                "is_responsible_for_child_or_qualifying_young_person_for_child_tax_credit",
                period,
            )
            & benunit.any(claimant & (hours >= WTC.min_hours.lower))
            & reaches_joint_hours(benunit, hours * claimant, WTC.min_hours.default)
        )
        return (individually_qualifies | jointly_qualifies) * element_for_year(
            WTC.elements.worker,
            period,
            where(
                individually_qualifies,
                worker_days(benunit, period, parameters),
                parent_days(benunit, period, parameters),
            ),
        )
