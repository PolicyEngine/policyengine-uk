from policyengine_uk.model_api import *


class severe_disability_minimum_guarantee_addition(Variable):
    label = "Severe disability-related increase"
    documentation = (
        "The additional amount for a severely disabled claimant (State Pension "
        "Credit Regulations 2002 reg 6(4)-(5) and Sch I paras 1-3). A single "
        "claimant qualifies if they receive a qualifying disability benefit, "
        "no other resident aged 18 or over counts, and no carer benefit is "
        "paid for caring for them (para 1(1)(a)). A couple qualify if both "
        "partners receive a qualifying benefit, no other resident counts, and "
        "a carer benefit is paid for at most one of them (para 1(1)(b)); or, "
        "failing that, if one partner receives a qualifying benefit, the other "
        "is certified blind or severely sight impaired, no other resident "
        "counts, and no carer benefit is paid for the first (para 1(1)(c)). "
        "For head (b) only, a partner who would receive a qualifying benefit "
        "but for a hospital stay is treated as in receipt (para 1(2)(b) to "
        "(bd)), as recorded by the inputs "
        "would_receive_aa_or_dla_care_but_for_hospital_stay and "
        "would_receive_pip_adp_padp_or_scottish_adult_dla_but_for_hospital_stay, "
        "which PolicyEngine UK's datasets do not set. Hospital deeming does "
        "not reach head (a), "
        "head (c)(i) or the para 2(2)(a) residence exception, which read "
        "actual receipt here. "
        "The amount is two rates for a couple under (b) with no carer benefit "
        "paid for either partner, unless a partner meets (b) only through "
        "para 1(2)(b) (Attendance Allowance or DLA care), and one rate "
        "otherwise (reg 6(5)). Read literally, reg 6(5)(b) does not exclude "
        "the PIP, ADP, Pension Age Disability Payment and Scottish adult DLA "
        "heads (1(2)(ba) to (bd)), so they keep the double rate. DMG 78050 "
        "reads the exclusion as also covering a partner treated as in receipt "
        "of PIP or ADP. Head (b)'s carer conditions count a carer benefit "
        "paid for caring for either partner, including one only treated as "
        "in receipt; heads (a) and (c) count one paid for the partner in "
        "actual receipt. Hospital deeming does not by itself make a partner "
        "eligible for the model's carer attribution, which reads the benefits "
        "a person actually receives (Carer's Allowance, for one, needs the "
        "cared-for person's benefit to be payable, SSCBA 1992 s.70(2)); a "
        "carer benefit for such a partner can be supplied through "
        "is_cared_for_by_carer_benefit_recipient. The "
        "pension-age Housing Benefit severe disability premium (HB(SPC) Regs "
        "2006 Sch 3 paras 6 and 12(1)) has nearly the same conditions and the "
        "same amounts, but counts an 18- or 19-year-old young person of "
        "another family as a non-dependant, and needs the claimant, not "
        "either partner, to qualify where the other partner is blind. Not "
        "modelled: backdating (para 1(2)(a), (c)); sight regained within 28 weeks "
        "(para 1(3)); polygamous marriages; and the para 2 and 3 exceptions "
        "listed on is_counted_resident_for_severe_disability_addition. "
        "is_cared_for_by_carer_benefit_recipient attributes each carer "
        "benefit to the person it is paid for caring for, and the legacy "
        "severe disability premium shares it. The attribution counts an award of "
        "Universal Credit which includes the carer element (para 1(4)), which "
        "has_uc_award_with_carer_element reads from the carer's award: a "
        "carer whose award comes to nil has no award and does not bar the "
        "addition. The model applies the same rule in Northern Ireland, "
        "where SR 2016/236 reg 31(7) inserted the same words into SPC Regs "
        "(NI) 2003 Sch 1 para 1, with the same amount parameter. Its hospital "
        "heads include para 1(2)(b) and the PIP head (ba) that SR 2016/228 "
        "reg 25(4) inserted, and its reg 6(5)(b) has the same 1(2)(b) "
        "exclusion. "
        "Blindness (is_blind) is not in the survey data, so in microsimulation the "
        "blind-partner route never applies and a blind resident is counted."
    )
    entity = BenUnit
    definition_period = YEAR
    value_type = float
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2002/1792/schedule/I/paragraph/1",
        "https://www.legislation.gov.uk/uksi/2002/1792/schedule/I/paragraph/2",
        "https://www.legislation.gov.uk/uksi/2002/1792/schedule/I/paragraph/3",
        "https://www.legislation.gov.uk/uksi/2002/1792/regulation/6",
        "https://www.legislation.gov.uk/nisr/2003/28/schedule/1/paragraph/1",
        "https://www.legislation.gov.uk/nisr/2016/236/regulation/31",
        "https://www.legislation.gov.uk/nisr/2016/216/regulation/30",
        "https://www.legislation.gov.uk/nisr/2016/228/regulation/25/made",
    )

    def formula(benunit, period, parameters):
        severe_disability = parameters(
            period
        ).gov.dwp.pension_credit.guarantee_credit.severe_disability
        person = benunit.members
        claimant_or_partner = person("is_claimant_or_partner", period)
        qualifies = person(
            "receives_severe_disability_addition_qualifying_benefit", period
        )
        qualifying = benunit.sum(claimant_or_partner & qualifies)
        other_partner_blind = benunit.any(
            claimant_or_partner & ~qualifies & person("is_blind", period)
        )
        # Para 1(2)(b) to (bd): for head (b) only, a partner who would be in
        # receipt but for a hospital stay is treated as in receipt.
        treated_by_1_2_b = person(
            "would_receive_aa_or_dla_care_but_for_hospital_stay", period
        )
        treated_by_1_2_ba_to_bd = person(
            "would_receive_pip_adp_padp_or_scottish_adult_dla_but_for_hospital_stay",
            period,
        )
        meets_head_b_receipt = qualifies | treated_by_1_2_b | treated_by_1_2_ba_to_bd
        head_b_qualifying = benunit.sum(claimant_or_partner & meets_head_b_receipt)
        # Reg 6(5)(b) pays two rates only where (b) is met "otherwise than by
        # virtue of paragraph 1(2)(b)": not where any partner meets (b)(i)
        # through 1(2)(b) alone.
        relies_on_1_2_b_alone = benunit.any(
            claimant_or_partner
            & treated_by_1_2_b
            & ~qualifies
            & ~treated_by_1_2_ba_to_bd
        )
        # How many qualifying claimants and partners someone receives a carer
        # benefit for caring for (the attribution is shared with the legacy
        # severe disability premium).
        cared_for = benunit.sum(
            claimant_or_partner
            & qualifies
            & person("is_cared_for_by_carer_benefit_recipient", period)
        )
        # Para 1(1)(b)(ii) and reg 6(5)(b) ask about a carer benefit "in
        # respect of caring for either partner", so count every partner it is
        # paid for, including one only treated as in receipt.
        head_b_cared_for = benunit.sum(
            claimant_or_partner
            & person("is_cared_for_by_carer_benefit_recipient", period)
        )
        # Para 1(1)(b) with reg 6(5): two rates, less one for each partner a
        # carer benefit is paid for (none if paid for both), and at most one
        # where a partner meets (b) only through para 1(2)(b). Para 1(1)(c):
        # one rate, from actual receipt. Para 1(1)(a): one rate.
        couple_rates = where(
            head_b_qualifying >= 2,
            min_(
                max_(2 - head_b_cared_for, 0),
                where(relies_on_1_2_b_alone, 1, 2),
            ),
            (qualifying == 1) & other_partner_blind & (cared_for == 0),
        )
        single_rates = (qualifying >= 1) & (cared_for == 0)
        rates = where(benunit("is_couple", period), couple_rates, single_rates)
        resides_alone = benunit(
            "meets_severe_disability_addition_residence_condition", period
        )
        return rates * resides_alone * severe_disability.addition * WEEKS_IN_YEAR
