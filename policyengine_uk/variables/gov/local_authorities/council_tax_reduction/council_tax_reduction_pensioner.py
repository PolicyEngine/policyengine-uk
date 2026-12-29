from policyengine_uk.model_api import *
from policyengine_uk.variables.household.demographic.country import Country


def younger_partner_applies(benunit, period, partners, over_age):
    """Whether only a partner under the qualifying age can be the applicant.

    Somebody liable for the council tax applies: the one named, if one is, or
    else either liable partner.
    """
    person = benunit.members
    liable = partners & person("council_tax_reduction_liable_person", period)
    named = liable & person("is_council_tax_reduction_applicant", period)
    applicant = liable & (named | ~benunit.project(benunit.sum(named) == 1))
    return benunit.any(applicant & ~over_age) & ~benunit.any(applicant & over_age)


def welsh_mixed_age_applicant(benunit, period):
    """The younger Welsh applicant whose choice determines the scheme."""
    person = benunit.members
    partners = person("is_council_tax_reduction_applicant_or_partner", period)
    over_age = person("has_attained_state_pension_credit_qualifying_age", period)
    chosen = (
        (benunit.household("country", period) == Country.WALES)
        & benunit.any(partners & over_age)
        & younger_partner_applies(benunit, period, partners, over_age)
    )
    if not chosen.any():
        return benunit.project(chosen)
    # Passporting benefits and ordinary UC awards already determine the scheme.
    chosen = (
        chosen
        & ~benunit("council_tax_reduction_relevant_income_based_benefit", period)
        & ~(
            benunit("is_uc_entitled", period)
            & ~benunit(
                "council_tax_reduction_uc_award_only_in_suspended_months", period
            )
        )
    )
    return benunit.project(chosen) & partners & ~over_age


class council_tax_reduction_pensioner(Variable):
    value_type = bool
    entity = BenUnit
    label = "Pensioner for Council Tax Reduction"
    documentation = (
        "Whether this family's claim falls under the pension-age Council Tax "
        "Reduction rules. In England and Wales the applicant must have "
        "reached the qualifying age for State Pension Credit. Only a partner "
        "liable for the council tax can apply. If both are liable and both or "
        "neither is named, the model assumes the older one applies. "
        "In Scotland either partner reaching that age suffices. In each "
        "case neither partner may be "
        "on Income Support, income-based Jobseeker's Allowance or "
        "income-related Employment and Support Allowance, or have an award of "
        "Universal Credit. A mixed-age couple on Universal Credit is therefore "
        "not a pensioner in England, Wales or Scotland. The model keeps one "
        "that has the award only while the minimum income floor is suspended "
        "for part of the year a pensioner. Wholly pension-age "
        "tax credit migrants whose upper UC age limit is waived under "
        "regulation 60A retain pensioner treatment in England from the "
        "2025-26 scheme year and Wales from 2026-27; Scotland treats their "
        "UC awards under the working-age rules. As in is_uc_eligible, the "
        "formula recognises a reg 60A award only where the claimant or "
        "partner reports Working Tax Credit. Other wholly pension-age "
        "UC input awards retain the model's approximation for an award "
        "awaiting termination or made in error. Each applicant's "
        "scheme follows their own family, so where families share the rent "
        "and each claims, a working-age family is assessed under the "
        "working-age rules even if the household head's family is "
        "pension-age, and the reverse. The shared applicable allowance uses "
        "this test, as does scheme selection: English claims that fail it "
        "fall to the local schemes, and Welsh and Scottish claims that fail it "
        "take the working-age rules (council_tax_reduction_devolved_working_age). "
        "The choice between the pensioner and working-age tariff income from "
        "capital, and the Scottish income rules, use it too."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2012/2885/regulation/3",
        "https://www.legislation.gov.uk/uksi/2025/39/regulation/1",
        "https://www.legislation.gov.uk/uksi/2025/39/regulation/4",
        "https://www.legislation.gov.uk/uksi/2012/2886/schedule/paragraph/3",
        "https://www.legislation.gov.uk/wsi/2013/3029/regulation/3",
        "https://www.legislation.gov.uk/wsi/2026/13/regulation/1",
        "https://www.legislation.gov.uk/wsi/2026/13/regulation/4",
        "https://www.legislation.gov.uk/ssi/2021/249/regulation/3",
        "https://www.legislation.gov.uk/ssi/2012/319/regulation/12",
        "https://www.legislation.gov.uk/ssi/2012/303/regulation/12",
        "https://www.legislation.gov.uk/uksi/2014/1230/regulation/60A",
        "https://www.legislation.gov.uk/ukpga/2002/21/section/3",
        "https://www.legislation.gov.uk/ukpga/2002/21/section/10",
    )

    def formula(benunit, period, parameters):
        person = benunit.members
        # The applicant and partner whose claim this is
        # (is_council_tax_reduction_applicant_or_partner), not the household
        # head's family.
        applicant_or_partner = person(
            "is_council_tax_reduction_applicant_or_partner", period
        )
        # SI 2012/2885 and WSI 2013/3029 reg 3(1)(a)(i) test the applicant's
        # age. Keep the older partner as the default if the choice is unclear.
        over_qualifying_age = person(
            "has_attained_state_pension_credit_qualifying_age", period
        )
        country = benunit.household("country", period)
        younger_applies = (
            (country == Country.ENGLAND) | (country == Country.WALES)
        ) & younger_partner_applies(
            benunit, period, applicant_or_partner, over_qualifying_age
        )
        attained_qualifying_age = benunit.any(
            applicant_or_partner & over_qualifying_age
        )
        # The benefit unit's Income Support, income-based JSA, income-related
        # ESA and Universal Credit belong to its claimant and partner. Where
        # the household head applies alone, they are not the applicant's.
        head_applies_alone = benunit("council_tax_reduction_head_applies_alone", period)
        income_related_benefit = (
            benunit("council_tax_reduction_relevant_income_based_benefit", period)
            & ~head_applies_alone
        )
        # The award before the benefit cap: the cap reduces an award
        # (UC Regs 2013 reg 81) rather than removing it. An ordinary award
        # counts where the applicant or partner is under the qualifying age
        # (UC Regs 2013 reg 3(2)(a)). A dependant is
        # neither: outside a head who applies alone, the applicant and partner
        # are the benefit unit's claimant and partner, and
        # is_claimant_or_partner presumes a member under 20 and at least 16
        # years younger than the claimant to be their child, so a pensioner's
        # 18- or 19-year-old does not count, whether or not is_parent
        # identifies the pensioner as the parent.
        working_age_applicant = benunit.any(applicant_or_partner & ~over_qualifying_age)
        # The model recognises reg 60A awards through the closure claim and
        # the Working Tax Credit reported by the claimant or partner, as
        # is_uc_eligible does. The waiver applies to a single pension-age
        # claimant or joint claimants both pension age, not mixed-age
        # couples, and only where they hold the Working Tax Credit award. A
        # couple claims the credit together (Tax Credits Act 2002 s.3(3)),
        # so both members hold its award (s.10(1)); the claimant holds no
        # part of an award another benefit-unit member claimed.
        claimant_or_partner = person("is_claimant_or_partner", period)
        pension_age_tax_credit_migrant = (
            benunit("claims_uc_at_legacy_closure", period)
            & (
                benunit.sum(
                    person("working_tax_credit_reported", period) * claimant_or_partner
                )
                > 0
            )
            & ~working_age_applicant
        )
        # Commencement alone does not determine the scheme: SI 2025/39
        # reg 1(3) applies from the financial year beginning April 2025;
        # WSI 2026/13 reg 1(3) from April 2026. Model years represent those
        # scheme years. SSI 2021/249 reg 3 has no reg 60A migrant exception.
        migrant_award_disregarded = (
            (country == Country.ENGLAND) & (period.start.year >= 2025)
        ) | ((country == Country.WALES) & (period.start.year >= 2026))
        # Other awards with no working-age applicant retain the existing
        # approximation for a final UC assessment-period run-on or an award
        # made in error (SI 2012/2885 reg 3(2); SSI 2021/249 reg 3(2)).
        # With student income a supplied payment is an award too, as in
        # council_tax_reduction_universal_credit_award. Without it, a payment
        # supplied for a family that the model finds no award for counts as
        # it did before student income was modelled.
        has_student_income = benunit.any(
            applicant_or_partner
            & person("is_uc_assessed_claimant", period)
            & (person("uc_student_income", period) > 0)
        )
        universal_credit_award = (
            (
                benunit("is_uc_entitled", period)
                | (has_student_income & (benunit("universal_credit", period) > 0))
            )
            & ~benunit(
                "council_tax_reduction_uc_award_only_in_suspended_months", period
            )
            & ~head_applies_alone
            & (
                working_age_applicant
                | (pension_age_tax_credit_migrant & ~migrant_award_disregarded)
            )
        )
        return (
            attained_qualifying_age
            & ~younger_applies
            & ~income_related_benefit
            & ~universal_credit_award
        )
