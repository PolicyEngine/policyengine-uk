from policyengine_uk.model_api import *


class pension_age_severe_disability_premium(Variable):
    value_type = float
    entity = BenUnit
    label = "Severe disability premium for pension-age Housing Benefit and CTR"
    documentation = (
        "Shared severe disability premium baseline for pension-age Housing "
        "Benefit and Council Tax Reduction. It returns severe_disability_premium "
        "where a claimant or partner has reached the qualifying age for State "
        "Pension Credit, retaining that premium's qualifying-benefit, carer "
        "attribution and non-dependant assumptions. The Great Britain "
        "pension-age Housing Benefit hospital rules in Sch 3 para 6(7), "
        "including the resident exception, and the one-rate cap in para 12 "
        "are applied downstream by housing_benefit_severe_disability_premium. "
        "The pensioner Council Tax Reduction schemes' hospital rules, which "
        "have the same cap but do not reach other residents, are applied by "
        "council_tax_reduction_pensioner_severe_disability_premium. "
        "They are not added to this shared baseline. "
        "Where only one partner qualifies and the other is blind, the "
        "qualifying partner is taken to claim, as a couple may agree under "
        "HB(SPC) reg 63(1) and the CTR schemes (England SI 2012/2885 Sch 8 "
        "para 4(1)). is_cared_for_by_carer_benefit_recipient attributes "
        "carers and counts a Universal Credit award with the carer element "
        "only where the carer's award comes to more than nil "
        "(has_uc_award_with_carer_element). Pension Credit has its own "
        "severe disability addition, residence exceptions, hospital rules "
        "and amount parameter, so a Pension Credit reform does not move "
        "this premium."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/214/schedule/3/paragraph/6",
        "https://www.legislation.gov.uk/uksi/2006/214/schedule/3/paragraph/12",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/3",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/63",
        "https://www.legislation.gov.uk/uksi/2012/2885/schedule/2/paragraph/6",
        "https://www.legislation.gov.uk/uksi/2012/2885/schedule/8/paragraph/4",
        "https://www.legislation.gov.uk/ssi/2012/319/schedule/1/paragraph/7",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/2/paragraph/6",
        "https://www.legislation.gov.uk/uksi/2002/1792/schedule/I/paragraph/1",
        "https://www.legislation.gov.uk/uksi/2002/1792/regulation/6",
    )

    def formula(benunit, period, parameters):
        # HB(SPC) Regs 2006 reg 5 and the CTR pensioner tests turn on a
        # claimant or partner having attained the qualifying age for State
        # Pension Credit; each programme's own switch then chooses the
        # schedule (benefits_premiums, council_tax_reduction_applicable_amount).
        person = benunit.members
        over_qualifying_age = benunit.any(
            person("is_claimant_or_partner", period)
            & person("has_attained_state_pension_credit_qualifying_age", period)
        )
        return where(
            over_qualifying_age, benunit("severe_disability_premium", period), 0
        )
