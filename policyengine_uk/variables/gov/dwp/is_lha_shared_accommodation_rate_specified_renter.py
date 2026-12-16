from policyengine_uk.model_api import *
from policyengine_uk.utils.uc_work_related_requirements import (
    other_member_of_single_claim,
)


class is_lha_shared_accommodation_rate_specified_renter(Variable):
    value_type = bool
    entity = BenUnit
    label = "LHA renter restricted to the shared accommodation rate"
    documentation = (
        "The Universal Credit specified-renter conditions (UC Regs 2013 Sch 4 "
        "paras 27 and 28): a single person, or a member of a couple claiming "
        "as a single person (reg. 3(3)), who is under the shared "
        "accommodation age threshold and not excepted by a disability benefit "
        "(para 29(5); armed forces independence payment counts as attendance "
        "allowance, reg. 2) or as a foster parent or adopter (para 29(9A)); "
        "not responsible for a child or qualifying young person; and with no "
        "Universal Credit non-dependant. The age and "
        "the exceptions are the renter's own: the other member of a couple "
        "claiming as a single person is neither the renter nor a "
        "non-dependant (para 9(2)(b)). Other paragraph 29 exceptions are not "
        "modelled. Housing Benefit has its own test: see "
        "is_housing_benefit_young_individual and housing_benefit_LHA_category."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/27",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/28",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/29",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/9",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/2",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/3",
    )

    def formula(benunit, period, parameters):
        p = parameters(period).gov.dwp.LHA
        person = benunit.members
        # UC Sch 4 para 28(2): "the renter is a single person (or a member of
        # a couple claiming as a single person) who (a) is under 35 years old;
        # and (b) is not an excepted person". Where a member of a couple
        # claims as a single person (reg. 3(3)), the renter is that member:
        # the other member's age and benefits do not count.
        claims_as_single_person = benunit(
            "uc_member_of_couple_claims_as_single_person", period
        )
        other_member = other_member_of_single_claim(person, period)
        renter = person("is_claimant_or_partner", period) & ~other_member
        renter_age = benunit.max(where(renter, person("age", period), -np.inf))
        # UC Sch 4 para 29(5): a renter under 35 receiving
        # attendance allowance (which includes armed forces independence
        # payment, reg 2), DLA or CDP care at the middle or highest rate, or
        # PIP or ADP daily living is excepted. Other para 29 exceptions (care
        # leavers, hostel residents, MAPPA, domestic abuse, modern slavery)
        # are not observed.
        excepted_disabled_renter = benunit.any(
            renter
            & (add(person, period, p.shared_accommodation_exception_benefits) > 0)
        )
        # Para 29(9A): a renter who satisfies the foster parent condition.
        excepted_foster_parent = benunit(
            "lha_renter_meets_foster_parent_condition", period
        )
        # UC reg 4(4) and Sch 4 para 28(3). Keep the UC responsibility
        # decision unless every child follows a non-dependant parent
        # to the claim that counts them (para 9(2)(g)).
        responsible_for_child = benunit(
            "is_responsible_for_child_or_qualifying_young_person_for_universal_credit",
            period,
        )
        child = person(
            "is_child_or_qualifying_young_person_for_universal_credit", period
        ) & ~person("is_uc_claimant", period)
        follows_parent = person("uc_non_dependant_claim", period) > 0
        all_children_transferred = (
            benunit.any(person("is_liable_for_household_rent", period))
            & benunit.any(child & follows_parent)
            & ~benunit.any(child & ~follows_parent)
        )
        return (
            (~benunit("is_couple", period) | claims_as_single_person)
            & (renter_age < p.shared_accommodation_age_threshold)
            & (~responsible_for_child | all_children_transferred)
            & ~benunit("lha_renter_has_non_dependant", period)
            & ~excepted_disabled_renter
            & ~excepted_foster_parent
        )
