from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.housing_benefit.non_dep_deduction._non_dependants import (
    is_on_legacy_income_related_benefit,
    universal_credit_award,
)
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.config import (
    is_england_pensioner_scheme,
)


class council_tax_reduction_alternative_maximum(Variable):
    value_type = float
    entity = BenUnit
    label = "Alternative maximum Council Tax Reduction"
    definition_period = YEAR
    unit = GBP
    documentation = (
        "The second adult rebate for an English pensioner who would claim "
        "Council Tax Reduction. The alternative uses the second adults' "
        "benefits and gross income, and the claimant's share of the bill. "
        "The model represents student disregards through the higher and "
        "further education flags, and the disregard for adults covered by "
        "Child Benefit. It uses the model's Council Tax liability and "
        "boarder and lodger payments to identify joint liability and rent "
        "paid to the householder. It allocates Child Benefit and tax "
        "credits to the benefit unit head and divides Universal Credit "
        "among the assessed claimants. Council Tax Benefit awards the "
        "higher of the ordinary and alternative amounts."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2012/2885/schedule/1/paragraph/4/2026-04-01",
        "https://www.legislation.gov.uk/uksi/2012/2885/schedule/1/paragraph/9/2026-04-01",
        "https://www.legislation.gov.uk/uksi/2012/2885/schedule/3/2026-04-01",
        "https://www.legislation.gov.uk/uksi/2012/2885/schedule/6/paragraph/27/2026-04-01",
    )

    def formula_2024(benunit, period, parameters):
        local = parameters(period).gov.local_authorities
        p = local.england.council_tax_reduction.pensioners.alternative_maximum
        person = benunit.members
        adult = (
            person("age", period) >= local.council_tax.discounts.resident_minimum_age
        )
        student = person("in_HE", period) | person("in_FE", period)
        child_benefit_applies = (
            (person("child_benefit_respective_amount", period) > 0)
            & person.benunit("would_claim_child_benefit", period)
            & ~person("is_claimant_or_partner", period)
        )
        counted = adult & ~student & ~child_benefit_applies
        liable = person("council_tax_reduction_liable_person", period)
        second_adult = counted & ~liable
        second_adults = benunit.max(person.household.sum(second_adult))

        # A couple whose members both count for discount cannot have a
        # second adult. The same applies to households with two or more
        # counted householders who share liability at the same rank.
        applicant_or_partner = person(
            "is_council_tax_reduction_applicant_or_partner", period
        )
        counted_applicants = benunit.sum(counted & applicant_or_partner)
        family_has_counted_liable_adult = person.benunit.any(counted & liable)
        benunit_head = person("is_benunit_head", period)
        counted_liable_families = benunit.max(
            person.household.sum(benunit_head & family_has_counted_liable_adult)
        )
        pays_rent = person("pays_rent_to_householder", period) | (
            add(person, period, ["rent_paid_as_boarder", "rent_paid_as_lodger"]) > 0
        )
        has_rent_payer = benunit.max(person.household.sum(adult & pays_rent)) > 0
        rent_paid_to_applicant = (
            benunit("benunit_contains_household_head", period) & has_rent_payer
        )
        eligible = (
            is_england_pensioner_scheme(
                benunit.household("country", period),
                benunit("council_tax_reduction_pensioner", period),
            )
            & benunit("council_tax_reduction_claimant_benunit", period)
            & benunit("would_claim_council_tax_reduction", period)
            & (second_adults > 0)
            & (counted_applicants < 2)
            & (counted_liable_families < 2)
            & ~rent_paid_to_applicant
        )

        on_benefit = is_on_legacy_income_related_benefit(person, period) | person(
            "is_on_pension_credit", period
        )
        all_receive_benefits = (
            benunit.max(person.household.sum(second_adult & ~on_benefit)) == 0
        )
        # Schedule 3 includes a disregarded adult's income in the bands if
        # their partner counts as a second adult.
        claimant_or_partner = person("is_claimant_or_partner", period)
        has_counted_partner = person.benunit.any(second_adult & claimant_or_partner)
        disregarded_partner = (
            adult & ~counted & ~liable & claimant_or_partner & has_counted_partner
        )
        banded_adult = (second_adult | disregarded_partner) & ~on_benefit
        all_other_adults_are_students = (
            benunit.max(person.household.sum(adult & ~student)) == second_adults
        )
        gross_income = person("council_tax_reduction_non_dep_gross_income", period)
        family_awards = (
            benunit.project(
                add(
                    benunit,
                    period,
                    ["child_benefit", "child_tax_credit", "working_tax_credit"],
                )
            )
            * benunit_head
        )
        uc_claimant = person("is_uc_assessed_claimant", period)
        uc_claimants = benunit.sum(uc_claimant)
        uc_income = uc_claimant * benunit.project(
            universal_credit_award(benunit, period) / max_(uc_claimants, 1)
        )
        weekly_gross_income = (
            benunit.max(
                person.household.sum(
                    where(banded_adult, gross_income + family_awards + uc_income, 0)
                )
            )
            / WEEKS_IN_YEAR
        )
        rate = where(
            all_receive_benefits,
            where(
                all_other_adults_are_students,
                p.qualifying_benefit_rates.student,
                p.qualifying_benefit_rates.standard,
            ),
            p.income_bands.calc(max_(weekly_gross_income, 0)),
        )
        # Schedule 1 paragraph 9 divides by all jointly liable people when
        # liability extends beyond the applicant and their partner.
        liable_people = benunit.max(person.household.sum(liable))
        divisor = where(liable_people > benunit.sum(liable), liable_people, 1)
        liability = benunit.household(
            "council_tax_reduction_maximum_eligible_liability", period
        )
        return where(eligible, rate * max_(liability, 0) / max_(divisor, 1), 0)
