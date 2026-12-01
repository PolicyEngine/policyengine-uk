from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dfe.maintenance_loans.maintenance_loan_living_arrangement import (
    MaintenanceLoanLivingArrangement,
)


class maintenance_loan_maximum(Variable):
    value_type = float
    entity = Person
    label = "Maximum maintenance loan before the means test"
    documentation = (
        "Full-year loan for living costs under the modelled Student Finance "
        "England schedule, before means-tested reductions. The amount includes "
        "any special support component within that schedule."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "maintenance_loan_eligible"
    reference = (
        "https://www.legislation.gov.uk/uksi/2011/1986/regulation/71",
        "https://www.legislation.gov.uk/uksi/2011/1986/regulation/80B",
        "https://www.legislation.gov.uk/uksi/2011/1986/regulation/80C",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.dfe.maintenance_loans
        benefit_schedule = person("maintenance_loan_entitled_to_benefits", period)
        maximum = p.full_time.maximum
        benefit_maximum = p.full_time.maximum_entitled_to_benefits
        living_arrangement = person("maintenance_loan_living_arrangement", period)
        full_time_amount = select(
            [
                living_arrangement
                == MaintenanceLoanLivingArrangement.LIVING_WITH_PARENTS,
                living_arrangement == MaintenanceLoanLivingArrangement.AWAY_IN_LONDON,
            ],
            [
                where(
                    benefit_schedule,
                    benefit_maximum.living_with_parents,
                    maximum.living_with_parents,
                ),
                where(
                    benefit_schedule,
                    benefit_maximum.away_in_london,
                    maximum.away_in_london,
                ),
            ],
            default=where(
                benefit_schedule,
                benefit_maximum.away_outside_london,
                maximum.away_outside_london,
            ),
        )
        return where(
            person("maintenance_loan_age_at_course_start", period) >= 60,
            p.over_60.max_amount,
            full_time_amount,
        )
