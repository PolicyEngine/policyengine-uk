from policyengine_uk.model_api import *
from policyengine_uk.utils.uc_award_periods import quarters_without_award
from policyengine_uk.variables.gov.hmrc.tax_free_childcare._top_up import (
    UNIVERSAL_CREDIT_AWARDS,
)


class tax_free_childcare_program_eligible(Variable):
    value_type = bool
    entity = Person
    label = "tax-free childcare program eligibility"
    definition_period = YEAR

    def formula(person, period, parameters):
        p = parameters(period).gov.hmrc.tax_free_childcare
        countable_programs = add(
            person.benunit,
            period,
            p.disqualifying_benefits,
        )
        # Universal Credit for some months of 2021-22 leaves the other quarters.
        benunit = person.simulation.populations["benunit"]
        quarters = quarters_without_award(benunit, period, parameters)
        if quarters is not None:
            others = [
                program
                for program in p.disqualifying_benefits
                if program not in UNIVERSAL_CREDIT_AWARDS
            ]
            other_programs = add(person.benunit, period, others) if others else 0
            countable_programs = where(
                benunit.project(quarters) > 0, other_programs, countable_programs
            )
        meets_uk_connection = person.benunit(
            "tax_free_childcare_meets_uk_connection",
            period,
        )
        return (countable_programs == 0) & meets_uk_connection
