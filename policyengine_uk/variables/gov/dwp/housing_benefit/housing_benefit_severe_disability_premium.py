from policyengine_uk.model_api import *


def _has_counted_resident(benunit, period, counted):
    """Apply the shared resident premises to actual or hospital-deemed receipt."""
    person = benunit.members
    family = person("is_claimant_or_partner", period) | person(
        "is_child_or_qualifying_young_person_for_child_benefit", period
    )
    # Counted residents of the household, less the claimant's family.
    in_household = benunit.max(person.household.sum(counted))
    ordinary_blocker = in_household > benunit.sum(counted & family)

    liable = person("is_liable_for_household_rent", period)
    apply_occupier_exclusion = benunit(
        "severe_disability_premium_joint_occupier_exclusion_applies", period
    ) & benunit.any(liable)
    # The assertion is relative to this family and year. It is never
    # inferred from rent liability or another family's assertion.
    # Own liable claimants and partners are already family: removing
    # them from both counts cancels exactly, leaving only other liable
    # claimants and partners excluded. Non-family adults remain counted.
    counted_after_exclusion = counted & ~liable
    filtered_in_household = benunit.max(person.household.sum(counted_after_exclusion))
    filtered_blocker = filtered_in_household > benunit.sum(
        counted_after_exclusion & family
    )
    return where(apply_occupier_exclusion, filtered_blocker, ordinary_blocker)


class housing_benefit_severe_disability_premium(Variable):
    value_type = float
    entity = BenUnit
    label = "Severe disability premium for pension-age Housing Benefit"
    documentation = (
        "Annual severe disability component of the pension-age Housing Benefit "
        "applicable amount, not a paid award. It starts from the shared "
        "pension_age_severe_disability_premium baseline. For a couple under "
        "Great Britain's pension-age Housing Benefit regulations, Sch 3 para "
        "6(7) deems covered disability-benefit receipt and a carer award "
        "suspended because the patient is in hospital. Disability receipt can "
        "be deemed for the claimant, partner or a resident whose receipt "
        "exempts them from the non-dependant condition in para 6(6). "
        "Both claimant and partner must qualify through actual or covered "
        "hospital-deemed receipt. Actual receipt takes precedence over a "
        "redundant hospital flag. Actual and adjudicated hospital-deemed carer "
        "awards are attributed only to qualifying claimant or partner members; "
        "one cared-for member gives one rate and two give no rate. "
        "Under para 12, the single-rate cap applies if the complete couple "
        "condition, including the resident exception, succeeds only through "
        "para 6(7). It applies to every disability hospital head in that "
        "paragraph, unlike Pension Credit's narrower rule. "
        "The existing family, young-person, age, blind-person, modelled "
        "liable-occupier and explicit joint-occupier-exclusion premises are "
        "retained. A remaining counted resident still blocks the premium. "
        "The shared baseline, including a supplied amount, is returned "
        "unchanged when hospital facts do not change the rate assessment, "
        "outside England, Scotland and Wales, under the working-age "
        "regulations, and outside the qualifying couple head. Hospital deeming "
        "does not grant receipt under paragraph 6(2)(a)'s single or lone-parent "
        "head. It can move a family from the actual absent-blind-partner "
        "single head to the couple assessment, including a zero component "
        "when both qualifying members have attributable carers. Council Tax "
        "Reduction and Pension Credit retain "
        "their separate rules. Hospital facts are caller-adjudicated annual "
        "snapshots; no hospital duration or within-year proration is calculated. "
        "Working-age Housing Benefit hospital deeming remains unmodelled by this "
        "component. Dataset population of the three hospital-state inputs is "
        "outside this component. These inputs default to false; if they are "
        "unpopulated, the shared assessment is retained. Callers must supply "
        "adjudicated hospital facts to exercise these rules."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/5",
        "https://www.legislation.gov.uk/uksi/2006/214/schedule/3/paragraph/6",
        "https://www.legislation.gov.uk/uksi/2006/214/schedule/3/paragraph/12",
    )

    def formula(benunit, period, parameters):
        baseline = benunit("pension_age_severe_disability_premium", period)
        p = parameters(period).gov.dwp.disability_premia
        person = benunit.members
        claimant_or_partner = person("is_claimant_or_partner", period)
        actual_receipt = person(
            "receives_severe_disability_premium_qualifying_benefit", period
        )
        hospital_receipt = person(
            "would_receive_aa_or_dla_care_but_for_hospital_stay", period
        ) | person(
            "would_receive_pip_adp_padp_or_scottish_adult_dla_but_for_hospital_stay",
            period,
        )
        actual_qualifying_member = claimant_or_partner & actual_receipt
        deemed_qualifying_member = claimant_or_partner & (
            actual_receipt | hospital_receipt
        )
        actual_counted = (
            (person("age", period) >= p.severe_non_dependant_age)
            & ~actual_receipt
            & ~person("is_blind", period)
        )
        actual_blocker = _has_counted_resident(benunit, period, actual_counted)
        deemed_blocker = _has_counted_resident(
            benunit, period, actual_counted & ~hospital_receipt
        )
        actual_carer = person("is_cared_for_by_carer_benefit_recipient", period)
        hospital_carer = person(
            "would_be_cared_for_by_carer_benefit_recipient_but_for_hospital_stay",
            period,
        )
        actual_cared_for = benunit.sum(actual_qualifying_member & actual_carer)
        deemed_cared_for = benunit.sum(
            deemed_qualifying_member & (actual_carer | hospital_carer)
        )
        is_couple = benunit("is_couple", period)
        couple = is_couple & (benunit.sum(claimant_or_partner) == 2)
        actual_condition = (
            couple
            & (benunit.sum(actual_qualifying_member) == 2)
            & ~actual_blocker
            & (actual_cared_for < 2)
        )
        deemed_couple_head = couple & (benunit.sum(deemed_qualifying_member) == 2)
        deemed_condition = deemed_couple_head & ~deemed_blocker & (deemed_cared_for < 2)
        actual_qualifying = benunit.sum(actual_qualifying_member)
        actual_partner_treated_as_absent = benunit.any(
            claimant_or_partner & ~actual_receipt & person("is_blind", period)
        )
        actual_single_condition = where(
            is_couple,
            (actual_qualifying == 1) & actual_partner_treated_as_absent,
            actual_qualifying >= 1,
        ) & (actual_cared_for == 0)
        # Compare with the actual shared head, including the absent-blind
        # single head, without inferring a rate from a supplied cash amount.
        actual_shared_rates = (
            where(
                is_couple & (actual_qualifying >= 2),
                max_(2 - actual_cared_for, 0),
                actual_single_condition,
            )
            * ~actual_blocker
        )
        deemed_rates = where(deemed_condition, max_(2 - deemed_cared_for, 0), 0)
        # Para 12(1)(b)(i) refers to the complete para 6(2)(b) condition.
        # Necessary hospital deeming of a resident therefore also caps it.
        depends_on_hospital_deeming = deemed_condition & ~actual_condition
        deemed_rates = where(
            depends_on_hospital_deeming, min_(deemed_rates, 1), deemed_rates
        )
        country = benunit.household("country", period)
        countries = country.possible_values
        great_britain = (
            (country == countries.ENGLAND)
            | (country == countries.SCOTLAND)
            | (country == countries.WALES)
        )
        # Immaterial and redundant facts retain the shared baseline exactly,
        # including a supplied amount, rather than recalculating it.
        apply_hospital_rule = (
            great_britain
            & benunit("housing_benefit_pension_age_regulations_apply", period)
            & deemed_couple_head
            & (deemed_rates != actual_shared_rates)
        )
        weekly_amount = select(
            [deemed_rates >= 2, deemed_rates == 1],
            [p.severe_couple, p.severe_single],
            default=0,
        )
        return where(apply_hospital_rule, weekly_amount * WEEKS_IN_YEAR, baseline)
