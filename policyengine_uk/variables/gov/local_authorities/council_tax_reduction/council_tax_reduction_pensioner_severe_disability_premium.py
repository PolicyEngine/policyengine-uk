from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.housing_benefit.housing_benefit_severe_disability_premium import (
    _has_counted_resident,
)
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction._hospital_stay import (
    has_paid_carer,
    receives_only,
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
        "hospital can bar the premium "
        "(has_non_dependant_for_severe_disability_premium). "
        "The rules read Housing Benefit's three hospital inputs, which default "
        "to false. For a couple they apply to, a benefit in payment counts only "
        "if the household's scheme lists it: Wales lists no "
        "Scottish benefits, England lists Adult Disability Payment from "
        "2023-24 and Carer Support Payment from 2025-26, and none of them "
        "lists Child Disability Payment for another "
        "resident. The shared premium, which everyone else keeps, does not make "
        "these distinctions. The caller sets a hospital input only for a benefit "
        "that the scheme lists. England and Wales also count a suspended armed "
        "forces independence payment as paid, for which the model has no input. "
        "The model says whom a paid carer cares for, as "
        "is_cared_for_by_carer_benefit_recipient does, but never gives one to a "
        "patient whose own carer's benefit stopped. "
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
    )

    def formula(benunit, period, parameters):
        baseline = benunit("pension_age_severe_disability_premium", period)
        person = benunit.members
        claimant_or_partner = person("is_claimant_or_partner", period)
        # SI 2012/2885 Sch 2 para 6(7)(a), (b), (ba), (e) and (f); WSI
        # 2013/3029 Sch 2 para 6(7)(a)-(b); SSI 2012/319 Sch 1 para 7(7)(a).
        benefit_stopped = person(
            "would_receive_aa_or_dla_care_but_for_hospital_stay", period
        ) | person(
            "would_receive_pip_adp_padp_or_scottish_adult_dla_but_for_hospital_stay",
            period,
        )
        # SI 2012/2885 Sch 2 para 6(7)(d); WSI 2013/3029 Sch 2 para 6(7)(d);
        # SSI 2012/319 Sch 1 para 7(7)(b).
        carer_award_stopped = person(
            "would_be_cared_for_by_carer_benefit_recipient_but_for_hospital_stay",
            period,
        )
        # The schemes began on 1 April 2013, and the model reads the law for
        # 2013 as at 1 January.
        in_hospital = claimant_or_partner & (benefit_stopped | carer_award_stopped)
        if period.start.year < 2014 or not np.any(in_hospital):
            return baseline

        country = person.household("country", period)
        countries = country.possible_values
        england = country == countries.ENGLAND
        scotland = country == countries.SCOTLAND
        wales = country == countries.WALES
        # The shared list also counts Child Disability Payment, which no scheme
        # lists for a resident (Scotland lists it for a partner), and Adult
        # Disability Payment, which Wales doesn't list and England does for
        # schemes from 2023-24 (SI 2023/16 reg 1(3)).
        child_payment = "has_middle_or_higher_cdp_care_award"
        no_adult_payment = wales | (england & (period.start.year < 2023))
        unlisted_only = receives_only(person, period, parameters, [child_payment]) | (
            no_adult_payment
            & receives_only(
                person, period, parameters, [child_payment, "adp_daily_living"]
            )
        )
        receives = (
            person("receives_severe_disability_premium_qualifying_benefit", period)
            & ~unlisted_only
        )
        # The hospital rules matter only for someone whose benefit did stop, so
        # an input that repeats a benefit still in payment changes nothing.
        rules_apply = benunit.any(
            claimant_or_partner & ((benefit_stopped & ~receives) | carer_award_stopped)
        )
        counts_as_receiving = claimant_or_partner & (receives | benefit_stopped)
        both_partners_qualify = (
            benunit("is_couple", period)
            & (benunit.sum(claimant_or_partner) == 2)
            & (benunit.sum(counts_as_receiving) == 2)
        )
        # The hospital rules are "for the purposes of sub-paragraph (2)(b)", which
        # asks whether the applicant and partner receive a benefit. Residents are
        # tested separately, and only one "receiving" a benefit, which means one
        # being paid it, is disregarded (England and Wales paras 6(6)(a) and 11,
        # Scotland paras 7(6)(a) and 12). So a resident whose benefit stopped in
        # hospital still bars the premium.
        p = parameters(period).gov.dwp.disability_premia
        barred_by_resident = benunit(
            "has_non_dependant_for_severe_disability_premium", period
        ) | _has_counted_resident(
            benunit,
            period,
            unlisted_only
            & (person("age", period) >= p.severe_non_dependant_age)
            & ~person("is_blind", period),
        )
        # Para 6(2)(b) (Scotland 7(2)(b)) allows a paid carer for only one of the
        # couple.
        paid_carer = has_paid_carer(
            person,
            period,
            award_stopped=carer_award_stopped,
            # England lists Carer Support Payment for schemes from 2025-26 (SI
            # 2025/39 reg 1(3)). Wales doesn't list it.
            support_payment_counts=scotland | (england & (period.start.year >= 2025)),
            carer_element_counts=True,
        )
        both_have_a_carer = (
            benunit.sum(claimant_or_partner & (carer_award_stopped | paid_carer)) == 2
        )
        # The single rate applies where the couple meet the test "only by virtue
        # of" the hospital rules, and where one of them has a carer (SI 2012/2885
        # Sch 2 Part 4; WSI 2013/3029 Sch 2 para 12(1); SSI 2012/319 Sch 1 para
        # 13(1)(b)(i)). A couple the rules apply to are always in one of those.
        amount = where(
            barred_by_resident | both_have_a_carer,
            0,
            p.severe_single * WEEKS_IN_YEAR,
        )
        return where(
            benunit("council_tax_reduction_pensioner", period)
            & benunit.any(england | scotland | wales)
            & both_partners_qualify
            & rules_apply,
            amount,
            baseline,
        )
