from policyengine_uk.model_api import *
from policyengine_uk.utils.couple_carer_award import (
    are_split,
    elder_then_less_work,
    split_elements,
)
from policyengine_uk.utils.rank_members import rank_members
from policyengine_uk.utils.uc_work_related_requirements import (
    other_member_of_single_claim,
)


class uc_carer_element_included_for_claimant(Variable):
    value_type = bool
    entity = Person
    label = "Universal Credit carer element included in respect of this claimant"
    documentation = (
        "Whether the Universal Credit award includes the carer element in "
        "respect of this person. Only a claimant (`is_uc_assessed_claimant`, "
        "less the other member of a single claim under reg. 3(3)) "
        "who has regular and substantial caring responsibilities for a "
        "severely disabled person "
        "(`uc_has_regular_and_substantial_caring_responsibilities`) "
        "qualifies, so a child or qualifying young person who cares does "
        "not. Where the education bar transfers Carer Support "
        "Payment for the same person, the model keeps that election and "
        "excludes the former recipient from the carer element. "
        "A claimant in respect of whom the award's LCWRA element is "
        "included has only that element. The LCWRA element is one per award; "
        "where it is included "
        "(`uc_LCWRA_element` positive) and more than one claimant has limited "
        "capability for work and work-related activity, the model takes it "
        "to be included in respect of one who is not a carer if there is "
        "one. Between two carers of the same person it leaves the carer "
        "benefit holder free to have the carer element. "
        "Where it is not included (an award of nil, as in the reg. 28 "
        "waiting period), a carer's limited capability does not displace the "
        "carer element. Joint claimants who both qualify have an element "
        "each unless they care for the same severely disabled person "
        "(`partners_care_for_same_severely_disabled_person`); then only one "
        "is included, which they elect or the Secretary of State decides, "
        "and the model takes the one who leaves the couple better off "
        "(`is_elected_couple_carer`). Between two carers of different people "
        "who both have limited capability, the LCWRA element goes to the "
        "elder. If they are the same age, it goes to one who earns too little "
        "for the extended childcare hours, then the one who earns less, then "
        "the one who works fewer hours, then a stated family or household "
        "head. "
        "From 2016-17, if either partner is entitled to Carer's Allowance "
        "or Carer Support Payment for that person, only that partner can "
        "have the element. If they are outside the claim or have the sole "
        "LCWRA element, neither partner gets the carer element, so the couple "
        "elect the other where that leaves them with more. This holds where "
        "an input says that both care for the same person. Where it is only "
        "the default, one partner can have the benefit and the other this "
        "element, as they may care for two people."
    )
    definition_period = YEAR
    reference = [
        dict(
            title="Welfare Reform Act 2012 s. 12(2)(c)",
            href="https://www.legislation.gov.uk/ukpga/2012/5/section/12",
        ),
        dict(
            title="Universal Credit Regulations 2013 reg. 29(1) to (6)",
            href="https://www.legislation.gov.uk/uksi/2013/376/regulation/29",
        ),
        dict(
            title="Social Security Contributions and Benefits Act 1992 s. 70(7ZA) to (7A)",
            href="https://www.legislation.gov.uk/ukpga/1992/4/section/70",
        ),
        dict(
            title="Universal Credit Regulations 2013 reg. 27(4)",
            href="https://www.legislation.gov.uk/uksi/2013/376/regulation/27",
        ),
        dict(
            title="Universal Credit Regulations 2013 reg. 30",
            href="https://www.legislation.gov.uk/uksi/2013/376/regulation/30",
        ),
    ]

    def formula(person, period, parameters):
        benunit = person.benunit
        # Reg. 29(1): "where a claimant has regular and substantial caring
        # responsibilities for a severely disabled person" (reg. 30).
        claimant = person(
            "is_uc_assessed_claimant", period
        ) & ~other_member_of_single_claim(person, period)
        carer = claimant & person(
            "uc_has_regular_and_substantial_caring_responsibilities", period
        )
        # Where the two may care for different people, one can have the benefit
        # and the other this element (couple_carer_award.split_holder). Where
        # education passed one partner's Carer Support Payment to the other,
        # the first can't have the element.
        split = are_split(person, period)
        without_benefit, passed_it_on = split_elements(person, period, parameters)
        carer = carer & ~passed_it_on
        limited_capability = claimant & person("uc_limited_capability_for_WRA", period)
        # Reg. 29(4): a carer with limited capability "(and, in the case of
        # joint claimants, the LCWRA element has not been included in respect
        # of the other claimant)" has "only the LCWRA element". The award has
        # one LCWRA element (reg. 27(4)); in respect of whom it is included
        # matters only when it is included.
        lcwra_included = benunit("uc_LCWRA_element", period) > 0
        # SSCBA 1992 s. 70(7ZA) and (7A): for one severely disabled person, only
        # one of two people may have either Carer's Allowance or this element.
        # Include a partner outside a reg. 3(3) single claim in this check.
        # Only a claimant can qualify for the element. The rule began on
        # 3 November 2015, so it applies from 2016-17 here.
        one_person = parameters(
            period
        ).gov.dwp.universal_credit.elements.carer.excludes_partner_with_carer_benefit
        same_person = benunit("partners_care_for_same_severely_disabled_person", period)
        carer_benefit = (
            one_person
            & same_person
            & ~split
            & person("is_claimant_or_partner", period)
            & person("is_entitled_to_carer_benefit", period)
        )
        # Reg. 29(3): the couple elect one of the two. The LCWRA element goes
        # to the carer benefit's holder last, so that they can have this one.
        not_elected = ~(same_person & person("is_elected_couple_carer", period))
        elder, *less_work = elder_then_less_work(person, period)
        lcwra_rank = rank_members(
            person,
            period,
            limited_capability,
            carer,
            carer_benefit,
            not_elected,
            elder,
            ~without_benefit,
            *less_work,
        )
        lcwra_claimant = limited_capability & lcwra_included & (lcwra_rank == 0)
        qualifies = carer & ~lcwra_claimant
        # Reg. 29(2): both joint claimants "if they both qualify for it, but
        # only if they are not caring for the same severely disabled person";
        # reg. 29(3): otherwise one, by election or the Secretary of State.
        may_have_it = qualifies & (carer_benefit | ~benunit.any(carer_benefit))
        carer_rank = rank_members(
            person, period, may_have_it, not_elected, elder, without_benefit, *less_work
        )
        return may_have_it & (~same_person | (carer_rank == 0))
