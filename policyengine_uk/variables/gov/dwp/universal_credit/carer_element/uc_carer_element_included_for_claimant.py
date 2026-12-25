from policyengine_uk.model_api import *
from policyengine_uk.utils.couple_carer_award import (
    stated_carer_benefit,
    unlimited_carer_benefit_entitlement,
)
from policyengine_uk.utils.entered_pay import entered_employment_income
from policyengine_uk.utils.rank_members import rank_members
from policyengine_uk.utils.single_precision import whole_pence
from policyengine_uk.utils.stated_heads import stated_heads
from policyengine_uk.utils.supplied_inputs import supplied_input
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
        "not. A claimant in respect of whom the award's LCWRA element is "
        "included has only that element. The LCWRA element is one per award; "
        "where it is included "
        "(`uc_LCWRA_element` positive) and more than one claimant has limited "
        "capability for work and work-related activity, the model takes it "
        "to be included in respect of one who is not a carer if there is "
        "one, and otherwise the elder, so the other keeps the carer element. "
        "Where it is not included (an award of nil, as in the reg. 28 "
        "waiting period), a carer's limited capability does not displace the "
        "carer element. Joint claimants who both qualify have an element "
        "each unless they care for the same severely disabled person "
        "(`partners_care_for_same_severely_disabled_person`); then only one "
        "is included, which they elect or the Secretary of State decides, "
        "and the model takes the elder. Between two of the same age, here and "
        "for the LCWRA element, it takes one who earns too little for "
        "extended childcare before one who earns enough, then the one who "
        "earns less, then the one who works fewer hours, then the head of "
        "the family. One person only can have Carer's Allowance or Carer "
        "Support Payment and this element for the same severely disabled "
        "person (SSCBA 1992 s. 70(7ZA) and (7A) from 3 November 2015; reg. "
        "29(1), (5) and (6)), so from 2016-17 "
        "a partner whose carer benefit is entered comes before all of that, "
        "then the only partner who could have one. Where both could and "
        "neither is entered, the couple may elect either (s. 70(7ZA)), so the "
        "model's own choice between them doesn't count here. Where both "
        "carers have limited capability, the LCWRA element is taken to be "
        "included for the one without an entered carer benefit. Where the "
        "partner with an entered carer benefit still cannot hold the carer "
        "element, because the LCWRA element is included for them, nobody "
        "does, if the couple is entered as caring for the same person; the "
        "default of that input is an assumption, which takes nothing away. "
        "A benefit held for part of the year, as in 2030-31 when the "
        "earnings taper starts, counts for the whole year."
    )
    definition_period = YEAR
    reference = [
        dict(
            title="Social Security Contributions and Benefits Act 1992 s. 70(7) and (7A)",
            href="https://www.legislation.gov.uk/ukpga/1992/4/section/70",
        ),
        dict(
            title="Welfare Reform Act 2012 s. 12(2)(c)",
            href="https://www.legislation.gov.uk/ukpga/2012/5/section/12",
        ),
        dict(
            title="Universal Credit Regulations 2013 reg. 29(1) to (4)",
            href="https://www.legislation.gov.uk/uksi/2013/376/regulation/29",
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
        # The elder comes first, then whoever earns less. Earnings come before
        # hours because extended childcare asks each partner to earn enough or
        # to have a benefit such as this element, whatever their hours. They
        # are those before any behavioural response or marginal rise in pay,
        # neither of which may move the element.
        earnings = entered_employment_income(person, period) + person(
            "self_employment_income", period
        )
        # The least each must earn depends on their own minimum wage, which is
        # lower for an apprentice.
        childcare = parameters(period).gov.dfe.extended_childcare_entitlement
        enough = (
            person("minimum_wage", period)
            * childcare.minimum_weekly_hours
            * WEEKS_IN_YEAR
        )
        elder_then_less_work = (
            -person("age", period),
            whole_pence(earnings) >= whole_pence(enough),
            earnings,
            person("hours_worked", period),
            *stated_heads(person, period),
        )
        # Reg. 29(1): "where a claimant has regular and substantial caring
        # responsibilities for a severely disabled person" (reg. 30).
        claimant = person(
            "is_uc_assessed_claimant", period
        ) & ~other_member_of_single_claim(person, period)
        carer = claimant & person(
            "uc_has_regular_and_substantial_caring_responsibilities", period
        )
        limited_capability = claimant & person("uc_limited_capability_for_WRA", period)
        # Reg. 29(4): a carer with limited capability "(and, in the case of
        # joint claimants, the LCWRA element has not been included in respect
        # of the other claimant)" has "only the LCWRA element". The award has
        # one LCWRA element (reg. 27(4)); in respect of whom it is included
        # matters only when it is included.
        lcwra_included = benunit("uc_LCWRA_element", period) > 0
        partner = person("is_claimant_or_partner", period)
        # From 3 November 2015.
        one_person = parameters(
            period
        ).gov.dwp.universal_credit.elements.carer.excludes_partner_with_carer_benefit
        stated = one_person & partner & stated_carer_benefit(person, period)
        lcwra_rank = rank_members(
            person, period, limited_capability, carer, stated, *elder_then_less_work
        )
        lcwra_claimant = limited_capability & lcwra_included & (lcwra_rank == 0)
        qualifies = carer & ~lcwra_claimant
        # Reg. 29(2): both joint claimants "if they both qualify for it, but
        # only if they are not caring for the same severely disabled person";
        # reg. 29(3): otherwise one, by election or the Secretary of State.
        same_person = benunit("partners_care_for_same_severely_disabled_person", period)
        # SSCBA 1992 s. 70(7) and (7A): one person only can have a carer benefit
        # or this element for the same severely disabled person.
        possible = (
            one_person & partner & unlimited_carer_benefit_entitlement(person, period)
        )
        carer_rank = rank_members(
            person, period, qualifies, ~stated, ~possible, *elder_then_less_work
        )
        same_person_entered = (
            supplied_input(
                benunit, "partners_care_for_same_severely_disabled_person", period
            )
            is not None
        )
        kept_from_partner = same_person_entered & benunit.any(stated) & ~stated
        return qualifies & (~same_person | ((carer_rank == 0) & ~kept_from_partner))
