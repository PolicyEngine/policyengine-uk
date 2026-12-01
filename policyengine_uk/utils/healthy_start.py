import numpy as np

from policyengine_uk.model_api import MONTHS_IN_YEAR, max_, min_, where


def linked_person(person, period, variable):
    """Find each supplied person ID within the child's own household."""
    target = person(variable, period)
    index = np.arange(person.count)
    if not np.any(target > 0):
        return person.filled_array(-1, dtype=int)
    household = person.simulation.household.members_entity_id
    # Person IDs can repeat across parallel household situations.
    person_id = person("person_id", period)
    keys = np.rec.fromarrays([household, person_id])
    targets = np.rec.fromarrays([household, target])
    order = np.argsort(keys, kind="stable")
    position = np.searchsorted(keys[order], targets)
    match = order[min_(position, len(order) - 1)]
    return where((target > 0) & (keys[match] == targets) & (match != index), match, -1)


def eldest_in_benunit(person, period, candidates):
    """Find the eldest candidate in each benefit unit."""
    rank = person.get_rank(person.benunit, -person("age", period), condition=candidates)
    index = np.arange(person.count)
    return person.benunit.max(where(candidates & (rank == 0), index, -1)).astype(int)


def mother_index(person, period):
    explicit = linked_person(person, period, "healthy_start_mother_id")
    gender = person("gender", period)
    identified = person("is_parent", period) & (gender == gender.possible_values.FEMALE)
    mother = eldest_in_benunit(person, period, identified)
    proxy = eldest_in_benunit(person, period, person("is_claimant_or_partner", period))
    target = person("healthy_start_mother_id", period)
    return where(target > 0, explicit, where(mother >= 0, mother, proxy))


def child_payee_index(person, period):
    explicit = linked_person(person, period, "healthy_start_child_payee_id")
    mother = mother_index(person, period)
    responsible = person("healthy_start_mother_has_parental_responsibility", period)
    proxy = eldest_in_benunit(person, period, person("is_claimant_or_partner", period))
    indices = where(
        explicit >= 0, explicit, where(responsible & (mother >= 0), mother, proxy)
    )
    return where(indices >= 0, indices, np.arange(person.count))


def award_shares(person, period, parameters):
    """Return the basic and maternal award shares, with the latter indexed by child."""
    dwp = parameters(period).gov.dwp
    p = dwp.healthy_start
    age = person("age", period)
    child = (age >= 0) & (age < p.child_age_limit)
    pregnant = (
        person("healthy_start_pregnancy_weeks", period) > p.pregnancy_week_threshold
    )
    country = person.household("country", period)
    ni = country == country.possible_values.NORTHERN_IRELAND
    covered = (
        ni
        | (country == country.possible_values.ENGLAND)
        | (country == country.possible_values.WALES)
    )
    if not np.any(covered & (child | pregnant)):
        return person.empty_array(), person.empty_array()

    couple = person("is_claimant_or_partner", period)
    mother = mother_index(person, period)
    has_mother = (mother >= 0) & (mother != np.arange(person.count))
    parental_responsibility = person(
        "healthy_start_mother_has_parental_responsibility", period
    )
    infant = child & (age < p.infant_age_limit)
    young = age < p.young_pregnancy_age_limit
    adult_pregnancy = pregnant & ~young
    young_pregnancy = (
        pregnant
        & young
        & ~person("healthy_start_pregnancy_immigration_excluded", period)
    )
    benunit = person.benunit

    no_ordinary_wtc = person.filled_array(True)
    ctc = person.filled_array(False)
    if dwp.tax_credits.active:
        no_ordinary_wtc = (benunit("working_tax_credit", period) <= 0) | benunit(
            "working_tax_credit_run_on", period
        )
        income_at_award = benunit("healthy_start_ctc_income_at_award", period)
        if np.any(income_at_award < 0):
            income_at_award = where(
                income_at_award < 0,
                benunit("tax_credits_current_year_income", period),
                income_at_award,
            )
        ctc = (
            (benunit("child_tax_credit", period) > 0)
            & (income_at_award <= p.ctc_income_limit)
            & no_ordinary_wtc
        )
    income_support = (benunit("income_support", period) > 0) & dwp.income_support.active
    jsa = (
        benunit("claimant_or_partner_jsa_income", period) > 0
    ) & dwp.JSA.income.active
    legacy = income_support | jsa | ctc
    legacy_child = legacy & no_ordinary_wtc
    basic = young_pregnancy | (adult_pregnancy & legacy) | (child & legacy_child)

    # England and Wales and Northern Ireland lowered the minimum maternal
    # age on the same day that each jurisdiction introduced the UC route.
    uc_open = where(ni, p.uc_northern_ireland, p.uc_england_wales)
    mother_age = age[mother]
    maternal_age_share = where(
        mother_age >= p.maternal_age_before_reform,
        1,
        (mother_age >= p.maternal_age_after_reform) * uc_open,
    )
    before_anniversary = person("healthy_start_before_delivery_anniversary", period)
    maternal = (
        child & (infant | before_anniversary) & legacy_child[mother]
    ) * maternal_age_share
    relevant_child = (age >= 0) & (age < p.relevant_child_age_limit) & ~couple
    legacy_parent = (
        relevant_child & legacy_child & ~person("is_looked_after_child", period)
    )
    basic = max_(
        basic,
        child * uc_open * has_mother * parental_responsibility * legacy_parent[mother],
    )

    if np.any(covered & adult_pregnancy & (basic < 1)):
        esa = benunit("claimant_or_partner_esa_income", period) > 0
        esa_share = benunit.max(
            where(couple, person("esa_income_payable_share", period), 0)
        )
        basic = max_(basic, adult_pregnancy * esa * esa_share)

    candidates = child | adult_pregnancy
    if np.any(
        covered & candidates & ((basic < uc_open) | (infant & (maternal < uc_open)))
    ):
        uc = (benunit("universal_credit", period) > 0) & (
            benunit("uc_earned_income_before_work_allowance", period)
            <= MONTHS_IN_YEAR * p.uc_earnings_limit
        )
        uc_dependent = person(
            "is_child_or_qualifying_young_person_for_universal_credit", period
        )
        uc_claimant = person("is_uc_assessed_claimant", period)
        uc_person = (candidates & uc_dependent) | (adult_pregnancy & uc_claimant)
        uc_parent = relevant_child & uc_dependent & uc
        basic = max_(
            basic,
            uc_open
            * (
                (uc & uc_person)
                | (child & has_mother & parental_responsibility & uc_parent[mother])
            ),
        )
        uc_mother = uc & (uc_claimant | uc_dependent)
        maternal = max_(
            maternal,
            infant
            * uc_open
            * uc_mother[mother]
            * (mother_age >= p.maternal_age_after_reform),
        )

    pc_open = where(ni, p.pc_northern_ireland, p.pc_england_wales)
    if np.any(
        covered & candidates & ((basic < pc_open) | (infant & (maternal < pc_open)))
    ):
        pc = benunit("pension_credit", period) > 0
        pc_dependent = person(
            "is_child_or_qualifying_young_person_for_pension_credit", period
        )
        pc_child_addition = benunit("child_minimum_guarantee_addition", period) > 0
        pc_with_child = pc & pc_child_addition
        pc_person = (candidates & pc_dependent & pc_with_child) | (
            adult_pregnancy & couple & pc
        )
        pc_parent = relevant_child & pc_dependent & pc_with_child
        basic = max_(
            basic,
            pc_open
            * (
                pc_person
                | (child & has_mother & parental_responsibility & pc_parent[mother])
            ),
        )
        pc_mother = pc_with_child & (couple | pc_dependent)
        maternal = max_(
            maternal,
            infant
            * pc_open
            * pc_mother[mother]
            * (mother_age >= p.maternal_age_after_reform),
        )

    return basic * covered, maternal * covered * has_mother


def sum_at_recipient(person, recipient, amount):
    return np.bincount(recipient, weights=amount, minlength=person.count)
