from policyengine_uk.model_api import *
from policyengine_uk.utils.dates import birth_day
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.working_age._applicant import (
    has_trading_loss,
)
from policyengine_uk.variables.gov.dwp.housing_benefit._child_disability_premiums import (
    child_disability_premium_benefit_conditions,
)
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.config import (
    is_kingston_upon_thames_working_age,
    is_merton_working_age,
    is_newham_working_age,
    is_westminster_working_age,
)


class council_tax_reduction_local_working_age_child_amounts(Variable):
    value_type = float
    entity = BenUnit
    label = "Local working-age Council Tax Reduction child amounts"
    documentation = (
        "Merton, Kingston upon Thames, Newham and Westminster add these "
        "amounts to the applicable amount of a working-age applicant whose "
        "family includes a child or young person: a weekly amount for each "
        "one, the disabled child premium and the enhanced disability premium "
        "for each one who qualifies, and the family premium while the council "
        "still pays it to new applicants. Merton and Newham also pay it on a "
        "claim they protect "
        "(council_tax_reduction_family_premium_protected). "
        "Kingston upon Thames leaves out the weekly amount for a third or "
        "later child born after 1 April 2017, and names no exceptions. Newham "
        "left it out from 2017-18 to 2025-26 for a child born on or after 6 "
        "April 2017 (1 April 2018 for claims running since before 6 April "
        "2017), unless (para 26(1)(bb)) the family had not more than one "
        "other child or young person, or a Child Tax Credit exception "
        "applied. From 28 November 2018 the exceptions (Child Tax Credit "
        "Regulations 2002, reg 9(1)) cover every first and second child in "
        "that credit's order, and a later child in some cases. Before that "
        "date the exception for a first or second child was narrower, and the "
        "model assumes the same result for 2017-18 and 2018-19. "
        "Neither limit removes a premium. Merton and Westminster set "
        "no limit. "
        "Kingston upon Thames's order, oldest first, and Newham's family size "
        "count only children and young persons in the applicant's family for "
        "Council Tax Reduction, so there a child placed for adoption takes no "
        "place. Newham's exceptions are Child Tax Credit's own, which count "
        "the children in that credit's family. "
        "It does not model the protection Westminster gave existing "
        "applicants when it ended the family premium, or the higher premium for "
        "some lone parents on benefit since April 1998. Kingston upon "
        "Thames's Schedule 3 paragraph 4(1A) ends the ordinary premium "
        "from May 2016. "
        "An applicant with Universal Credit has the Universal Credit maximum "
        "amount instead of the applicable amount this variable feeds "
        "(legacy_council_tax_reduction), so the amount here has no effect on "
        "that applicant's own means test. On a Newham bill shared with a "
        "pensioner the model limits the reductions together to the tax due "
        "(simulated_council_tax_reduction_benunit), so a larger award for one "
        "family with children can leave less for another working-age family, "
        "with or without children or Universal Credit. "
        "Where the household head applies "
        "alone (council_tax_reduction_head_applies_alone), the model assumes "
        "the head has no children in their family. Pensioners and every other "
        "council's applicants get nil here."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.merton.gov.uk/sites/default/files/2026-03/Council%20Tax%20Reduction%20Scheme%20L%20B%20Merton%202026-27.pdf",
        "https://www.kingston.gov.uk/sites/default/files/2026-03/Council%20Tax%20Reduction%20Scheme%202026%20-%202027.pdf",
        "https://www.newham.gov.uk/downloads/file/8575/council-tax-reduction-scheme-2025",
        "https://www.newham.gov.uk/downloads/file/10753/council-tax-reduction-scheme-2026",
        "https://www.westminster.gov.uk/sites/default/files/media/documents/council-tax-support-scheme-for-2026-27.pdf",
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/3",
        "https://www.legislation.gov.uk/ukpga/2002/21/section/9",
        "https://www.legislation.gov.uk/uksi/2002/2007/regulation/9/2025-04-06",
    )

    def formula(benunit, period, parameters):
        local_authorities = parameters(period).gov.local_authorities
        merton, kingston, newham, westminster = [
            council.council_tax_reduction.working_age.applicable_amount
            for council in (
                local_authorities.merton,
                local_authorities.kingston_upon_thames,
                local_authorities.newham,
                local_authorities.westminster,
            )
        ]
        person = benunit.members
        local_authority = benunit.household("local_authority", period)
        country = benunit.household("country", period)
        pensioner = benunit("council_tax_reduction_pensioner", period)

        child = person("is_child_or_young_person_for_council_tax_reduction", period)
        born = birth_day(person, period)
        # Kingston upon Thames, para 26(1)(b)(i): the third and later children.
        position = person.get_rank(benunit, born, condition=child) + 1
        counted_in_kingston = (position <= kingston.child_limit) | (
            born < kingston.child_limit_born_from
        )

        # Newham, para 26(1)(bb)(i): the family contains not more than one other
        # child or young person.
        small_family = benunit.project(benunit.sum(child)) <= newham.child_limit
        # Newham, para 26(1)(bb)(ii): a Child Tax Credit exception. That credit's
        # family can differ from this one, so its own order decides who is a first
        # or second child (reg 9(1)(b) of the Child Tax Credit Regulations).
        # is_CTC_child_limit_exception covers the children after them (reg 9(1)(a)).
        # Both read that credit's child limit, so a reform of it moves this limb too.
        ctc_child_limit = parameters(
            period
        ).gov.dwp.tax_credits.child_tax_credit.limit.child_count
        ctc_position = person("ctc_child_limit_position", period)
        ctc_exception = ((ctc_position > 0) & (ctc_position <= ctc_child_limit)) | (
            person("is_CTC_child_limit_exception", period)
        )
        loss = has_trading_loss(benunit, period)
        existing_claim = (
            benunit("council_tax_reduction_claim_before_april_2017", period) & ~loss
        )
        born_from = where(
            benunit.project(existing_claim),
            newham.existing_claim_child_limit_born_from,
            newham.child_limit_born_from,
        )
        counted_in_newham = (born < born_from) | small_family | ctc_exception

        disabled, _ = child_disability_premium_benefit_conditions(person, period)
        # Newham's Sch 3 para 13(d) adds a young person, but not a child,
        # with an armed forces independence payment.
        newham_disabled = disabled | (
            person("is_qualifying_young_person_for_child_benefit", period)
            & (person("armed_forces_independence_payment", period) > 0)
        )
        enhanced = person(
            "meets_council_tax_reduction_enhanced_disability_premium_condition", period
        )
        # For an adult in Kingston upon Thames that variable reads
        # is_enhanced_disabled_for_benefits. A child qualifies here on the
        # awards in the council's Sch 3 para 12.
        kingston_enhanced = (
            add(person, period, kingston.child_enhanced_disability_premium_benefits) > 0
        )
        has_child = benunit(
            "is_responsible_for_child_or_young_person_for_council_tax_reduction", period
        )

        protected = (
            benunit("council_tax_reduction_family_premium_protected", period) & ~loss
        )

        def weekly_amount(p, counted, disabled, enhanced, protected_premium=0):
            each_child = (
                counted * p.child_or_young_person
                + disabled * p.disabled_child_premium
                + enhanced * p.child_enhanced_disability_premium
            )
            # While a council pays every family the premium, a protected one
            # gets it once.
            family_premium = max_(p.family_premium, protected * protected_premium)
            # Main used the previous April rate for Kingston. Preserve the
            # entire assessment for families outside this change (#3536).
            if p is kingston and period.start.year == 2016:
                previous = parameters(
                    period.last_year
                ).gov.local_authorities.kingston_upon_thames.council_tax_reduction.working_age.applicable_amount
                family_premium = where(loss, previous.family_premium, family_premium)
            return benunit.sum(child * each_child) + has_child * family_premium

        weekly = select(
            [
                is_merton_working_age(local_authority, country, pensioner),
                is_kingston_upon_thames_working_age(
                    local_authority, country, pensioner
                ),
                is_newham_working_age(local_authority, country, pensioner),
                is_westminster_working_age(local_authority, country, pensioner),
            ],
            [
                weekly_amount(
                    merton,
                    True,
                    disabled,
                    enhanced,
                    merton.protected_family_premium,
                ),
                weekly_amount(
                    kingston, counted_in_kingston, disabled, kingston_enhanced
                ),
                weekly_amount(
                    newham,
                    counted_in_newham,
                    newham_disabled,
                    enhanced,
                    newham.protected_family_premium,
                ),
                weekly_amount(westminster, True, disabled, enhanced),
            ],
            default=0,
        )
        applicant_family = ~benunit("council_tax_reduction_head_applies_alone", period)
        return applicant_family * weekly * WEEKS_IN_YEAR
