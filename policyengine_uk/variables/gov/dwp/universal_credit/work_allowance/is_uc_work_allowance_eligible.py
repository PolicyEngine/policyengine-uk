from policyengine_uk.model_api import *


class is_uc_work_allowance_eligible(Variable):
    value_type = bool
    entity = BenUnit
    label = "Family receives a Universal Credit Work Allowance"
    definition_period = YEAR
    reference = "https://www.legislation.gov.uk/uksi/2013/376/regulation/22"

    def formula_2013_04_29(benunit, period, parameters):
        return benunit.any(benunit.members("is_uc_assessed_claimant", period))

    # Annual periods pick up the April 2016 change in model year 2016.
    def formula_2016(benunit, period, parameters):
        person = benunit.members
        # Reg. 22(1)(b)(i): there is no work allowance "where a single
        # claimant does not have, or neither of joint claimants has,
        # responsibility for a child or qualifying young person or limited
        # capability for work". A dependant's limited capability is not the
        # claimant's. Where a member of a couple claims as a single person,
        # the deduction is the one joint claimants would have (reg. 22(3)),
        # so the partner's limited capability counts.
        has_LCW = benunit.any(
            person("is_uc_assessed_claimant", period)
            & person("uc_limited_capability_for_work", period)
        )
        has_children = benunit(
            "is_responsible_for_child_or_qualifying_young_person_for_universal_credit",
            period,
        )
        return has_LCW | has_children
