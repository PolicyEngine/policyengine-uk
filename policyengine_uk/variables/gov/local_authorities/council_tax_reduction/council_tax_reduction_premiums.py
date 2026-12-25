from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.working_age._applicant import (
    disability_benefit_stopped_in_hospital,
)


class council_tax_reduction_premiums(Variable):
    value_type = float
    entity = BenUnit
    label = "Council Tax Reduction disability and carer premiums"
    documentation = (
        "The disability and carer premiums in the Council Tax Reduction "
        "applicable amount. A pensioner (council_tax_reduction_pensioner) has "
        "the pension-age schedule (the severe disability and carer premiums, "
        "and the disabled child and enhanced disability premiums for each "
        "qualifying child or young person in the family), anyone else the "
        "working-age schedule. Where the applicant is the benefit unit's "
        "claimant, these are the benefit unit's premiums: for a pensioner, "
        "pension_age_benefits_premiums, with the pensioner schemes' own severe "
        "disability premium "
        "(council_tax_reduction_pensioner_severe_disability_premium) in place "
        "of the shared one, plus "
        "council_tax_reduction_pensioner_child_disability_premiums; otherwise "
        "working_age_benefits_premiums, with Council Tax Reduction's own "
        "severe disability, enhanced disability and carer premiums in place "
        "of the shared ones. In Scotland, Wales, Merton, Kingston upon Thames, "
        "Newham and Westminster the working-age disability premium also counts "
        "an applicant or partner whose disability benefit stopped because of a "
        "hospital stay, unless the applicant has limited capability for work "
        "(council_tax_reduction_applicant_has_limited_capability_for_work) or "
        "the family has Universal Credit. A Scottish applicant whose partner is "
        "the patient and has no part in the Universal Credit award still gets "
        "it. Outside Scotland, Personal Independence Payment that stopped counts "
        "only where the patient is the applicant. Only a person liable for the "
        "council tax can apply. Only Scotland and Merton list Scotland's own "
        "payments (disability_benefit_stopped_by_hospital_stay). A benefit first "
        "awarded during the stay and never paid does not count "
        "(disability_benefit_first_awarded_during_hospital_stay), except one of "
        "Scotland's own payments in Scotland, where they count from 2023-24. "
        "Limited capability for work and Universal Credit do not take away "
        "a disability premium that disability_premium already gives. The "
        "hospital inputs cover the care and daily living components, not a "
        "mobility component, lowest rate care component or armed forces "
        "independence payment that stopped, and they add no enhanced "
        "disability premium. "
        "Where the household head applies "
        "alone (council_tax_reduction_head_applies_alone), they are the "
        "premiums of a single claimant on the head's own circumstances, under "
        "the same conditions: the disability premium on her own disability and "
        "the enhanced disability premium on the scheme's condition "
        "(meets_council_tax_reduction_enhanced_disability_premium_condition), "
        "both working age only; the severe disability "
        "premium if she receives a qualifying benefit, no carer benefit is "
        "paid for caring for her, and no other resident aged 18 or over is "
        "her non-dependant (everyone else in the household, since she has no "
        "partner or children, unless they receive a qualifying benefit or are "
        "blind); and the carer premium if she is entitled to a carer benefit. "
        "At working age the benefit unit's carer premium comes from "
        "council_tax_reduction_carer_premium, which in Scotland also counts "
        "an award of Universal Credit which includes the carer element. "
        "Whom a carer benefit is paid for caring for comes from "
        "is_cared_for_by_carer_benefit_recipient, which gives a carer in her "
        "own benefit unit to her but a carer in another benefit unit only to "
        "that unit's claimants and partners. So a carer outside her benefit "
        "unit does not end her severe disability premium, though in law they "
        "would. Such a carer is under 18, blind or on a qualifying benefit, "
        "since any other resident aged 18 or over already bars the premium as "
        "her non-dependant."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2012/2885/schedule/1/paragraph/6",
        "https://www.legislation.gov.uk/uksi/2012/2885/schedule/2",
        "https://www.legislation.gov.uk/ssi/2012/319/regulation/20",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/1/paragraph/1",
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/3",
        "https://www.legislation.gov.uk/uksi/2006/214/schedule/3",
        "https://www.legislation.gov.uk/ssi/2021/249/schedule/1/paragraph/6",
        "https://www.legislation.gov.uk/uksi/2012/2886/appendix/3/regulation/10/made",
        "https://www.merton.gov.uk/sites/default/files/2026-03/Council%20Tax%20Reduction%20Scheme%20L%20B%20Merton%202026-27.pdf",
        "https://www.kingston.gov.uk/sites/default/files/2026-03/Council%20Tax%20Reduction%20Scheme%202026%20-%202027.pdf",
        "https://www.newham.gov.uk/downloads/file/10753/council-tax-reduction-scheme-2026",
    )

    def formula(benunit, period, parameters):
        pensioner = benunit("council_tax_reduction_pensioner", period)
        disability = parameters(period).gov.dwp.disability_premia
        # Added only where the shared disability premium is not already due.
        stopped_in_hospital = disability_benefit_stopped_in_hospital(
            benunit, period, parameters
        )
        hospital_disability_premium = (
            stopped_in_hospital
            * ~(benunit("disability_premium", period) > 0)
            * (
                benunit("is_single", period) * disability.disability_single
                + benunit("is_couple", period) * disability.disability_couple
            )
            * WEEKS_IN_YEAR
        )
        # The working-age severe disability premium takes Council Tax
        # Reduction's own family test (council_tax_reduction_severe_disability_
        # premium), and the working-age carer premium its own caring test
        # (council_tax_reduction_carer_premium); both differ from the shared
        # premiums only in Scotland. The enhanced disability premium takes the
        # scheme's own condition (council_tax_reduction_enhanced_disability_
        # premium).
        benefit_unit_premiums = where(
            pensioner,
            # A pensioner's premiums include the disabled child and enhanced
            # disability premiums for the family's children and young persons
            # (SI 2012/2885 Sch 1 para 6(1)(d); WSI 2013/3029 Sch 1 para
            # 1(1)(d); SSI 2012/319 reg 20(d)). The severe disability premium
            # follows the pensioner schemes' hospital rules
            # (council_tax_reduction_pensioner_severe_disability_premium).
            benunit("pension_age_benefits_premiums", period)
            + (
                benunit(
                    "council_tax_reduction_pensioner_severe_disability_premium", period
                )
                - benunit("pension_age_severe_disability_premium", period)
            )
            + benunit(
                "council_tax_reduction_pensioner_child_disability_premiums", period
            ),
            benunit("working_age_benefits_premiums", period)
            + hospital_disability_premium
            + (
                benunit("council_tax_reduction_severe_disability_premium", period)
                - benunit("severe_disability_premium", period)
            )
            + (
                benunit("council_tax_reduction_enhanced_disability_premium", period)
                - benunit("enhanced_disability_premium", period)
            )
            + (
                benunit("council_tax_reduction_carer_premium", period)
                - benunit("carer_premium", period)
            ),
        )
        head_applies_alone = benunit("council_tax_reduction_head_applies_alone", period)
        person = benunit.members
        head = person(
            "is_council_tax_reduction_applicant_or_partner", period
        ) & benunit.project(head_applies_alone)

        def head_has(condition):
            return benunit.any(head & condition)

        carer = parameters(period).gov.dwp.carer_premium
        # The severe disability premium's non-dependants: every resident aged
        # 18 or over outside the applicant's family who neither receives a
        # qualifying benefit nor is blind (has_non_dependant_for_severe_
        # disability_premium). The head's family is the head alone.
        counted = (
            (person("age", period) >= disability.severe_non_dependant_age)
            & ~person("receives_severe_disability_premium_qualifying_benefit", period)
            & ~person("is_blind", period)
        )
        others_counted = benunit.max(person.household.sum(counted)) - benunit.sum(
            counted & head
        )
        severe = (
            head_has(
                person("receives_severe_disability_premium_qualifying_benefit", period)
                & ~person("is_cared_for_by_carer_benefit_recipient", period)
            )
            & (others_counted == 0)
        ) * disability.severe_single
        # A head who applies alone holds no Universal Credit award of her own
        # (the benefit unit's claimant and partner hold its award), so
        # Scotland's carer element limb (council_tax_reduction_carer_premium)
        # never reaches her.
        carer_premium = (
            head_has(person("is_entitled_to_carer_benefit", period)) * carer.single
        )
        # The pension-age schedules have no adult disability or enhanced
        # disability premium.
        head_disabled = stopped_in_hospital | head_has(
            person("is_disabled_for_benefits", period)
            | (person("adult_disability_payment", period) > 0)
            | (person("child_disability_payment", period) > 0)
        )
        disability_premiums = ~pensioner * (
            head_disabled * disability.disability_single
            + head_has(
                person(
                    "meets_council_tax_reduction_enhanced_disability_premium_condition",
                    period,
                )
            )
            * disability.enhanced_single
        )
        head_premiums = (disability_premiums + severe + carer_premium) * WEEKS_IN_YEAR
        return where(head_applies_alone, head_premiums, benefit_unit_premiums)
