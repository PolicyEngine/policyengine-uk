from policyengine_uk.model_api import *


class is_uc_work_allowance_eligible(Variable):
    value_type = bool
    entity = BenUnit
    label = "Family receives a Universal Credit Work Allowance"
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/22",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/22/2015-04-15",
    )

    def formula(benunit, period, parameters):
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
        # Until 11 April 2016 everyone in Great Britain had one (reg. 22 as
        # first in force). Northern Ireland had no Universal Credit yet.
        before = parameters(
            period
        ).gov.dwp.universal_credit.means_test.work_allowance_before_april_2016
        country = benunit.household("country", period)
        in_ni = country == country.possible_values.NORTHERN_IRELAND
        return has_LCW | has_children | (bool(before.in_effect) & ~in_ni)
