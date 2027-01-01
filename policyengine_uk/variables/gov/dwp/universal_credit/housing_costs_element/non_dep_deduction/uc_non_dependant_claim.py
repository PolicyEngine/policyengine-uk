from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.housing_benefit.non_dep_deduction._non_dependants import (
    lives_elsewhere,
)
from policyengine_uk.variables.gov.dwp.universal_credit.housing_costs_element.non_dep_deduction._uc_claims import (
    child_responsibility,
    household_units,
    housing_claims,
    young_adult_exclusion_share,
)
from policyengine_uk.variables.gov.dwp.is_benefit_unit_non_dependant_for_universal_credit import (
    non_dependant_within_benefit_unit,
)
from policyengine_uk.variables.household.income._householder_rent import (
    close_relative_of_householder,
    commercial_payer_excluded_by_uc,
    uc_commercial_payer,
)


class uc_non_dependant_claim(Variable):
    value_type = int
    entity = Person
    label = "Universal Credit claim counting this non-dependant"
    documentation = (
        "One-based position of the benefit unit in this household. Zero or "
        "a position beyond the last unit means no non-dependant claim. "
        "An adult counts in the claim named in "
        "uc_non_dependant_first_treated_by if it can count them. Otherwise "
        "a lodger's claim, or a claim for a family's own separate rent, "
        "keeps the adults recorded in that family. For anyone else the "
        "model tries the household head's family first, then the other "
        "tenants in input order. A nil award does not rule out a claim. "
        "A claimant aged 18 to 21 who gets no housing costs element for most "
        "of the year (uc_young_adult_housing_costs_excluded) comes after "
        "every other claim. Someone away on armed forces operations "
        "(is_away_on_armed_forces_operations) keeps a place only with their "
        "own parent. A non-dependant recorded with a claimant at least "
        "the presumed parent-child age gap older counts only in that "
        "family, even if it has no rent liability. In their own family with a "
        "partner still at home, use uc_non_dependant_first_treated_by "
        "to name the parent's claim. "
        "A hospital patient of more than 52 weeks "
        "(is_hospital_patient_for_over_52_weeks) counts in none, but their "
        "child who still lives in the home does. "
        "Children and qualifying young people follow the responsible adult "
        "where the claim can count them. A child whose "
        "householder_relationship is PARENT stays with the householder if "
        "the householder is a claimant in that unit. A child placed for "
        "adoption stays with the adopter. Otherwise the model assumes the "
        "claimant and partner are responsible unless only other adults are "
        "marked as parents. It ignores the is_parent flags of the "
        "householder and their partner for a child recorded as "
        "NOT_CLOSE_RELATIVE. If parents go to "
        "different claims, the child's own history can select only a "
        "claim counting a resident responsible adult. In input order, "
        "prefer claims of resident adults when there is no match. If "
        "none can, no claim counts the child. "
        "If you enter this for one person, enter it for every non-dependant in "
        "the simulation: anyone without an entry then counts in no claim."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/4",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/4A",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/5",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/2/paragraph/5",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/9",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/11",
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/4/paragraph/8",
    )

    def formula(person, period, parameters):
        benunit = person.simulation.populations["benunit"]
        order, start, size = household_units(benunit, period)
        direct, lodging, separate, tenant = housing_claims(benunit, period)
        head = benunit("benunit_contains_household_head", period)
        history = person("uc_non_dependant_first_treated_by", period)
        head_first = history == history.possible_values.HOUSEHOLD_HEAD_FAMILY
        other_first = history == history.possible_values.OTHER_JOINT_OCCUPIERS
        foster = person("is_lha_foster_child", period)
        # Para 11(6). Nobody counts someone who has left the home for good. Their
        # child who still lives there needs a claim, so find the parent's first.
        gone = lives_elsewhere(person, period)
        local = person("is_benefit_unit_non_dependant_for_universal_credit", period) | (
            gone & non_dependant_within_benefit_unit(person, period)
        )
        # Para 9(2)(d) excludes every commercial payer, relatives included.
        outside = person(
            "is_non_dependant_of_household_head", period
        ) & ~commercial_payer_excluded_by_uc(person, period)
        young = person("is_child_for_universal_credit", period) | person(
            "is_qualifying_young_person_for_universal_credit", period
        )
        payer = uc_commercial_payer(person, period)
        claimant = person("is_uc_assessed_claimant", period)
        child = (
            person("is_child_or_qualifying_young_person_for_universal_credit", period)
            & ~payer
        )
        # Keep the model's fallback for a young person heading a separate
        # unit or one without a recorded responsible adult.
        independent = ~young | (child & (claimant | ~person.benunit.any(claimant)))
        pool = (outside | local | (foster & ~payer)) & independent
        source = benunit.members_entity_id
        # Sch 2 para 1(1)(a) and Sch 4 para 9(2)(d). A claimant with a separate
        # bill is a renter, even if their qualifying young person pays it. So is
        # a joint tenant known only by a share of the rent.
        pool &= ~(claimant & (separate | tenant)[source])
        # Para 9(2)(e). Treat the head, their partner and resident close
        # relatives as the payee's household, however relatives are recorded.
        payee_household = (
            person("is_resolved_household_head", period)
            | (head[source] & claimant)
            | close_relative_of_householder(person, period)
        )
        # An adult recorded in the head's own family lives in that household too,
        # unless their relationship says otherwise.
        relationship = person("householder_relationship", period)
        with_head = head[source] & (
            relationship == relationship.possible_values.UNKNOWN
        )
        excluded = lodging[source] & payee_household
        keeps_own = local & separate[source] & ~excluded
        # Para 11(5)(d). Only the parents' claim keeps a son or daughter who
        # is away on operations. The parents' family contains them, or the
        # history names it.
        # Someone alone in a family without a claimant has no parent there.
        away = person("is_away_on_armed_forces_operations", period)
        # A claimant could be a parent or stepparent even without a tenancy.
        # A partner of similar age does not identify the parental family.
        renter = tenant | lodging | separate
        age = person("age", period)
        family = parameters(period).household.demographic.benefit_unit
        gap = family.presumed_child.minimum_age_gap
        oldest = person.benunit.max(where(claimant, age, -np.inf))
        in_family = (
            local
            & person.benunit.any(claimant)
            & (renter[source] | ~(head_first | other_first) | (oldest - age >= gap))
        )
        # Paras 4A to 4C. A claim without a housing element treats nobody as a
        # non-dependant, so another claim comes first. In 2016-17 the rule
        # began in the last week, after the claims had counted everyone.
        barred = young_adult_exclusion_share(benunit, period, parameters) > 0.5
        claim = np.zeros_like(source)
        best = np.zeros_like(source)
        # Compare one family position at a time across all homes, without
        # forming a population-wide person-by-family matrix.
        for slot in range(size.max(initial=0)):
            unit = order[start + np.minimum(slot, size - 1)]
            same = unit == source
            shared = direct[unit] & ~(lodging[unit] & (payee_household | with_head))
            shared &= ~((foster | claimant) & same)
            # Para 9(2)(f). The stated first claim, then a family's own
            # separate bill, then the head's family, then input order.
            named = where(head[unit], head_first, other_first)
            shared &= ~away | where(
                in_family, same, named | ~(head_first | other_first)
            )
            stated = shared & named
            keeps = keeps_own & same
            priority = select(
                [stated, keeps, shared & head[unit], shared],
                [8, 7, 6, 5],
                default=0,
            )
            priority = where(barred[unit], max_(priority - 4, 0), priority)
            choose = pool & (slot < size) & (priority > best)
            claim[choose] = slot + 1
            best[choose] = priority[choose]

        # Para 9(2)(e),(g). A child in the payee's household can follow
        # only a responsible adult whose claim does not pay the householder.
        assigned = claim > 0
        lodger = np.zeros_like(assigned)
        counted_by = order[start[assigned] + claim[assigned] - 1]
        lodger[assigned] = lodging[counted_by]
        # Para 9(2)(f),(g). Only a resident adult can match the child's
        # history. Keep the provisional claim of a lone absent parent so
        # their child at home still has a room.
        by_head = np.zeros_like(assigned)
        by_other = np.zeros_like(assigned)
        by_head[assigned] = head[counted_by] & ~gone[assigned]
        by_other[assigned] = (
            direct[counted_by]
            & ~head[counted_by]
            & ~lodging[counted_by]
            & ~gone[assigned]
        )
        for children, responsible in child_responsibility(person, period):
            eligible = responsible & assigned
            eligible &= ~gone | ~person.benunit.any(eligible & ~gone)
            candidates = where(eligible, claim, np.inf)
            first = person.benunit.min(candidates)
            if lodger.any():
                first = where(
                    payee_household,
                    person.benunit.min(where(lodger, np.inf, candidates)),
                    first,
                )
            if (child & (head_first | other_first)).any():
                named = select(
                    [head_first, other_first],
                    [
                        person.benunit.min(where(by_head, candidates, np.inf)),
                        person.benunit.min(where(by_other, candidates, np.inf)),
                    ],
                    default=np.inf,
                )
                first = where(np.isfinite(named), named, first)
            claim = where(
                child & ~claimant & children & np.isfinite(first), first, claim
            )
        return where(gone, 0, claim)
