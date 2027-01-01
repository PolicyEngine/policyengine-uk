from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.housing_benefit.housing_benefit_severe_disability_premium import (
    _has_counted_resident,
)
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction._hospital_stay import (
    has_listed_carer,
    receives_only,
    stated_carer_benefit_counts,
    stopped_benefit_counts,
)
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.council_tax_reduction_pensioner import (
    welsh_mixed_age_applicant,
)
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.working_age._applicant import (
    possible_applicants,
    working_age_applicant_or_partner,
)


class council_tax_reduction_pensioner_severe_disability_premium(Variable):
    value_type = float
    entity = BenUnit
    label = "Severe disability premium for pensioner Council Tax Reduction"
    documentation = (
        "The severe disability premium in a pensioner's Council Tax Reduction "
        "applicable amount: pension_age_severe_disability_premium with the "
        "hospital rules of the English, Welsh and Scottish pensioner schemes. "
        "For a couple, an applicant or partner who has been a hospital patient "
        "for more than 28 days counts as still receiving the disability benefit "
        "that stopped because of the stay, and a carer whose benefit stopped "
        "because the person they care for is in hospital counts as still paid. "
        "Where a hospital stay stopped any of these benefits, a couple who both "
        "receive a disability benefit, or count as receiving one, get the "
        "single rate, or none if each of them has a carer who is paid or "
        "counts as paid. "
        "The rules never help a single applicant, and they do not reach another "
        "resident. The schemes disregard only a resident who is receiving a "
        "qualifying benefit or is blind, so one whose benefit stopped in "
        "hospital can bar the premium until they have been a patient for more "
        "than 52 weeks (is_hospital_patient_for_over_52_weeks) "
        "(has_non_dependant_for_severe_disability_premium). "
        "The rules read Housing Benefit's three hospital inputs, which default "
        "to false. For a couple they apply to, a benefit counts only if the "
        "household's scheme lists it, whether it is in payment or stopped. "
        "Wales lists no Scottish benefits. England lists Adult Disability "
        "Payment from 2023-24, Pension Age Disability Payment and Carer Support "
        "Payment from 2025-26, and Scottish Adult Disability Living Allowance "
        "from 2026-27. Universal Credit's carer element counts from 2016-17 in "
        "England and Scotland and from 2017-18 in Wales. Child Disability "
        "Payment counts only in Scotland, for "
        "the applicant's partner: not for the applicant or another resident. "
        "disability_benefit_stopped_by_hospital_stay and "
        "carer_benefit_for_caring_for_this_person say which benefit it is. "
        "Where they don't, one that stopped is taken to be one that the scheme "
        "lists. In England and Wales, where only a partner under pension age can "
        "apply, because they alone are named as the applicant or are liable for the "
        "council tax, the couple belong in the working-age scheme, "
        "so the pensioner hospital rules never raise their premium. "
        "The model holds Pension Age Disability Payment and Scottish "
        "Adult Disability Living Allowance in payment as the benefits that they "
        "replaced, so it counts those everywhere. "
        "The shared premium does not make these distinctions, and everyone else "
        "keeps it, including a couple who do not both have a benefit that their "
        "scheme lists. England and Wales also count a suspended armed "
        "forces independence payment as paid, for which the model has no input. "
        "is_cared_for_by_carer_benefit_recipient says who has a paid carer. The "
        "carer doesn't count where the benefit stated for them is one that the "
        "scheme leaves out, or where none is stated and a carer at home who "
        "could be theirs gets only such a benefit. If another carer at home who "
        "could be theirs gets a listed benefit, a couple without the shared "
        "premium get none here either. "
        "council_tax_reduction_premiums reads this variable only for a "
        "pensioner whose benefit unit's claimant is the applicant."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2012/2885/schedule/2/paragraph/6",
        "https://www.legislation.gov.uk/uksi/2012/2885/schedule/2/part/4",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/2/paragraph/6",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/2/paragraph/12",
        "https://www.legislation.gov.uk/ssi/2012/319/schedule/1/paragraph/7",
        "https://www.legislation.gov.uk/ssi/2012/319/schedule/1/part/4",
        "https://www.legislation.gov.uk/ssi/2012/319/regulation/12",
    )

    def formula(benunit, period, parameters):
        baseline = benunit("pension_age_severe_disability_premium", period)
        return hospital_premium(benunit, period, parameters, baseline)


def hospital_premium(benunit, period, parameters, baseline, *, working_age=False):
    """Apply the couple-only hospital rule and its single-rate limit.

    WSI 2013/3029 Sch 7 para 11(5), SSI 2012/303 Sch 1 para 11(5)
    and SSI 2021/249 Sch 1 para 13(5) mirror the pensioner rule.
    """
    person = benunit.members
    claimant_or_partner = (
        working_age_applicant_or_partner(person, period)
        if working_age
        else person("is_claimant_or_partner", period)
    )
    aa_or_dla_stopped = person(
        "would_receive_aa_or_dla_care_but_for_hospital_stay", period
    )
    other_benefit_stopped = person(
        "would_receive_pip_adp_padp_or_scottish_adult_dla_but_for_hospital_stay",
        period,
    )
    carer_award_stopped = person(
        "would_be_cared_for_by_carer_benefit_recipient_but_for_hospital_stay",
        period,
    )
    in_hospital = claimant_or_partner & (
        aa_or_dla_stopped | other_benefit_stopped | carer_award_stopped
    )
    if np.any(in_hospital):
        country = person.household("country", period)
        countries = country.possible_values
        england = country == countries.ENGLAND
        scotland = country == countries.SCOTLAND
        wales = country == countries.WALES
        year = period.start.year
        # England's scheme lists Adult Disability Payment from 2023-24 (SI 2023/16
        # reg 1(3)), Pension Age Disability Payment and Carer Support Payment from
        # 2025-26 (SI 2025/39 reg 1(3)) and Scottish Adult Disability Living
        # Allowance from 2026-27 (SI 2026/27). Wales lists none of them.
        if working_age:
            # At the April snapshot, SSI 2021/249 Sch 1 para 13 as made
            # lists CDP. ADP follows in the amended list, then PADP and
            # Scottish adult DLA. Wales lists none of these payments.
            adult_payment_counts = scotland & (year >= 2022)
            support_payment_counts = scotland & (year >= 2024)
            pension_age_payment_counts = scotland & (year >= 2025)
            scottish_adult_dla_counts = scotland & (year >= 2025)
        else:
            adult_payment_counts = scotland | (england & (year >= 2023))
            support_payment_counts = scotland | (england & (year >= 2025))
            pension_age_payment_counts = scotland | (england & (year >= 2025))
            scottish_adult_dla_counts = scotland | (england & (year >= 2026))
        element = parameters(
            period
        ).gov.local_authorities.council_tax_reduction.pensioners.severe_disability_premium_counts_uc_carer_element
        carer_element_counts = (
            (england & element.england)
            | (scotland & element.scotland)
            | (wales & element.wales)
        )
        # SI 2012/2885 Sch 2 para 6(7)(a), (b), (ba), (e) and (f); WSI
        # 2013/3029 Sch 2 para 6(7)(a)-(b); SSI 2012/319 Sch 1 para 7(7)(a).
        benefit_stopped = aa_or_dla_stopped | (
            other_benefit_stopped
            & stopped_benefit_counts(
                person,
                period,
                adult_payment_counts=adult_payment_counts,
                pension_age_payment_counts=pension_age_payment_counts,
                scottish_adult_dla_counts=scottish_adult_dla_counts,
            )
        )
        # SI 2012/2885 Sch 2 para 6(7)(d); WSI 2013/3029 Sch 2 para 6(7)(d);
        # SSI 2012/319 Sch 1 para 7(7)(b).
        stopped_carer = carer_award_stopped & stated_carer_benefit_counts(
            person,
            period,
            support_payment_counts=support_payment_counts,
            carer_element_counts=carer_element_counts,
        )
        # The shared list also counts Child Disability Payment, which no scheme
        # lists for the applicant or a resident, and Adult Disability Payment.
        child_payment = "has_middle_or_higher_cdp_care_award"
        unlisted_only = receives_only(person, period, parameters, [child_payment]) | (
            (wales | (england & ~adult_payment_counts))
            & receives_only(
                person, period, parameters, [child_payment, "adp_daily_living"]
            )
        )
        if working_age:
            # Scotland lists CDP for either adult and for residents.
            unlisted_only = wales & unlisted_only
        receives_shared = person(
            "receives_severe_disability_premium_qualifying_benefit", period
        )
        receives = receives_shared & ~unlisted_only
        # Scotland lists Child Disability Payment for the partner (para
        # 7(2)(b)(ii)), so there one of the couple who can apply needs another
        # benefit. Only a liable person over the qualifying age can apply under
        # this scheme (SSI 2012/319 reg 12(1)): the one named, if one is.
        liable = (
            claimant_or_partner
            & person("council_tax_reduction_liable_person", period)
            & person("has_attained_state_pension_credit_qualifying_age", period)
        )
        named = liable & person("is_council_tax_reduction_applicant", period)
        can_apply = named | (liable & ~benunit.project(benunit.sum(named) == 1))

        def both_receive(counted):
            counted = claimant_or_partner & counted
            with_child_payment = (
                claimant_or_partner & scotland & (counted | receives_shared)
            )
            return (benunit.sum(counted) == 2) | (
                (benunit.sum(with_child_payment) == 2)
                & benunit.any(counted & can_apply)
            )

        both_partners_qualify = (
            benunit("is_couple", period)
            & (benunit.sum(claimant_or_partner) == 2)
            & both_receive(receives | benefit_stopped)
        )
        # The hospital rules matter only if the couple need a benefit that stopped,
        # or a carer's benefit stopped. An input that repeats a benefit still in
        # payment changes nothing.
        rules_apply = ~both_receive(receives) | benunit.any(
            claimant_or_partner & stopped_carer
        )
        # The hospital rules are "for the purposes of sub-paragraph (2)(b)", which
        # asks whether the applicant and partner receive a benefit. Residents are
        # tested separately, and only one "receiving" a benefit, which means one
        # being paid it, is disregarded (England and Wales paras 6(6)(a) and 11,
        # Scotland paras 7(6)(a) and 12). So a resident whose benefit stopped in
        # hospital still bars the premium.
        p = parameters(period).gov.dwp.disability_premia
        barred_by_resident = benunit(
            "has_non_dependant_for_council_tax_reduction_severe_disability_premium"
            if working_age
            else "has_non_dependant_for_severe_disability_premium",
            period,
        ) | _has_counted_resident(
            benunit,
            period,
            unlisted_only
            & (person("age", period) >= p.severe_non_dependant_age)
            & ~person("is_blind", period)
            & ~person("is_hospital_patient_for_over_52_weeks", period),
        )
        # The pensioner schemes of England and Wales cover only an applicant who has
        # reached the qualifying age (SI 2012/2885 and WSI 2013/3029 reg 3), and
        # either of a couple can apply if they are liable for the council tax. A
        # couple whose working-age partner applies get no more from the hospital
        # rules of a scheme that isn't theirs. Where a carer's benefit stopped, the
        # rules lower the premium, as they do in the working-age schemes.
        applicant = possible_applicants(benunit, period)
        over_age = person("has_attained_state_pension_credit_qualifying_age", period)
        working_age_partner_applies = (
            benunit.any(applicant & ~over_age)
            & ~benunit.any(applicant & over_age)
            & benunit.any(england | wales)
        )
        # Para 6(2)(b) (Scotland 7(2)(b)) allows a paid carer for only one of the
        # couple.
        paid_carer, possible_carer, listed_at_home, matched = has_listed_carer(
            person,
            period,
            award_stopped=carer_award_stopped,
            support_payment_counts=support_payment_counts,
            carer_element_counts=carer_element_counts,
        )
        both_have_a_carer = (
            benunit.sum(claimant_or_partner & (stopped_carer | paid_carer)) == 2
        )
        # Where one carer at home gets a listed benefit and another doesn't, and
        # nobody says whose carer is whose, keep the shared premium's answer.
        needs_one = claimant_or_partner & ~stopped_carer & possible_carer
        both_might_have_a_carer = (
            benunit.sum(claimant_or_partner & (stopped_carer | possible_carer)) == 2
        ) & (benunit.sum(needs_one) <= benunit.max(listed_at_home))
        # The single rate applies where the couple meet the test "only by virtue
        # of" the hospital rules, and where one of them has a carer (SI 2012/2885
        # Sch 2 Part 4; WSI 2013/3029 Sch 2 para 12(1); SSI 2012/319 Sch 1 para
        # 13(1)(b)(i)). A couple the rules apply to are always in one of those.
        amount = where(
            barred_by_resident
            | both_have_a_carer
            | (both_might_have_a_carer & (baseline == 0)),
            0,
            p.severe_single * WEEKS_IN_YEAR,
        )
        # A second couple without a stopped award can gain or lose a
        # resident carer too. They retain the ordinary double rate when
        # neither partner has a carer (no hospital cap for this couple).
        original = person("is_cared_for_by_carer_benefit_recipient", period)
        changed = benunit.sum(claimant_or_partner & matched) != benunit.sum(
            claimant_or_partner & original
        )
        amount = where(
            changed
            & ~rules_apply
            & ~barred_by_resident
            & ~benunit.any(claimant_or_partner & paid_carer),
            p.severe_couple * WEEKS_IN_YEAR,
            amount,
        )
        rules_apply = rules_apply | changed
        if working_age:
            # Preserve the existing Welsh mixed-age route for a stopped
            # carer award alone. Other couples need a stopped disability award.
            covered = benunit.any(welsh_mixed_age_applicant(benunit, period)) | (
                benunit("council_tax_reduction_devolved_working_age", period)
                & benunit.any(claimant_or_partner & benefit_stopped)
            )
            return where(
                covered & both_partners_qualify & rules_apply, amount, baseline
            )
        return where(
            benunit("council_tax_reduction_pensioner", period)
            & benunit.any(england | scotland | wales)
            & both_partners_qualify
            & rules_apply,
            where(working_age_partner_applies, min_(amount, baseline), amount),
            baseline,
        )
    return baseline
