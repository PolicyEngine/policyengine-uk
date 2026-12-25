from policyengine_uk.model_api import *
from policyengine_uk.utils.entered_pay import entered_employment_income
from policyengine_uk.utils.rank_members import rank_members
from policyengine_uk.utils.single_precision import whole_pence
from policyengine_uk.utils.stated_heads import stated_heads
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
        "person (SSCBA 1992 s. 70(7) and (7A); reg. 29(1), (5) and (6)), so "
        "a partner entitled to either comes before all of that. Where that "
        "partner reports the allowance but cannot hold the element, because "
        "the LCWRA element is included for them, nobody does. Where the "
        "model chose who has the allowance, the couple could as well have "
        "elected the other, so the other holds the element."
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
        lcwra_rank = rank_members(
            person, period, limited_capability, carer, *elder_then_less_work
        )
        lcwra_claimant = limited_capability & lcwra_included & (lcwra_rank == 0)
        qualifies = carer & ~lcwra_claimant
        # Reg. 29(2): both joint claimants "if they both qualify for it, but
        # only if they are not caring for the same severely disabled person";
        # reg. 29(3): otherwise one, by election or the Secretary of State.
        same_person = benunit("partners_care_for_same_severely_disabled_person", period)
        # SSCBA 1992 s. 70(7) and (7A): one person only can have a carer benefit
        # or this element for the same severely disabled person.
        entitled = person("is_claimant_or_partner", period) & person(
            "is_entitled_to_carer_benefit", period
        )
        reported = entitled & (person("carers_allowance_reported", period) > 0)
        partner_reports_it = benunit.any(reported) & ~entitled
        carer_rank = rank_members(
            person, period, qualifies, ~entitled, *elder_then_less_work
        )
        return qualifies & (~same_person | ((carer_rank == 0) & ~partner_reports_it))
