from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.housing_benefit.housing_benefit_severe_disability_premium import (
    _assessed_hospital_rates,
    _in_great_britain,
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
        "A couple who meet the condition only through these rules get the "
        "single rate. "
        "A carer who counts as paid for one of the couple also leaves the "
        "single rate, and carers who count as paid for both leave none. "
        "The rules never help a single applicant, and they do not reach another "
        "resident. The schemes disregard only a resident who is receiving a "
        "qualifying benefit or is blind, so one whose benefit stopped in "
        "hospital can bar the premium "
        "(has_non_dependant_for_severe_disability_premium). "
        "This uses Housing Benefit's calculation and the same three hospital "
        "inputs, which default to false. Housing Benefit differs for residents: "
        "the model ignores one whose benefit stopped in hospital there. "
        "The lists of benefits differ a little between the schemes: England "
        "and Wales also count a suspended armed forces independence payment "
        "as paid, for which the model has no input, and Wales lists no "
        "Scottish benefits. The caller sets an input only for a benefit that "
        "the household's scheme lists. "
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
        # SI 2012/2885 Sch 2 para 6(7)(a), (b), (ba), (e) and (f); WSI
        # 2013/3029 Sch 2 para 6(7)(a)-(b); SSI 2012/319 Sch 1 para 7(7)(a).
        hospital_receipt = person(
            "would_receive_aa_or_dla_care_but_for_hospital_stay", period
        ) | person(
            "would_receive_pip_adp_padp_or_scottish_adult_dla_but_for_hospital_stay",
            period,
        )
        # SI 2012/2885 Sch 2 para 6(7)(d); WSI 2013/3029 Sch 2 para 6(7)(d);
        # SSI 2012/319 Sch 1 para 7(7)(b).
        hospital_carer = person(
            "would_be_cared_for_by_carer_benefit_recipient_but_for_hospital_stay",
            period,
        )
        # The single rate applies where the couple's condition is met "only by
        # virtue of" the hospital rules (SI 2012/2885 Sch 2 Part 4; WSI
        # 2013/3029 Sch 2 para 12(1); SSI 2012/319 Sch 1 para 13(1)(b)(i)).
        rates, actual_rates, couple = _assessed_hospital_rates(
            benunit, period, parameters, hospital_receipt, hospital_carer
        )
        # The hospital rules are "for the purposes of sub-paragraph (2)(b)", which
        # asks whether the applicant and partner receive a benefit. Residents are
        # tested separately, and only one "receiving" a benefit, which means one
        # being paid it, is disregarded (England and Wales paras 6(6)(a) and 11,
        # Scotland paras 7(6)(a) and 12). So a resident whose benefit stopped in
        # hospital still bars the premium.
        barred_by_resident = benunit(
            "has_non_dependant_for_severe_disability_premium", period
        )
        hospital_rules_change_the_rate = (
            benunit("council_tax_reduction_pensioner", period)
            & _in_great_britain(benunit.household("country", period))
            & couple
            & ~barred_by_resident
            & (rates != actual_rates)
        )
        p = parameters(period).gov.dwp.disability_premia
        weekly_amount = select(
            [rates >= 2, rates == 1],
            [p.severe_couple, p.severe_single],
            default=0,
        )
        return where(
            hospital_rules_change_the_rate, weekly_amount * WEEKS_IN_YEAR, baseline
        )
