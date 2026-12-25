from policyengine_uk.model_api import *


class would_receive_pip_adp_padp_or_scottish_adult_dla_but_for_hospital_stay(Variable):
    value_type = bool
    entity = Person
    label = (
        "Would receive PIP or ADP daily living, Pension Age Disability Payment "
        "or Scottish adult DLA care but for a hospital stay"
    )
    documentation = (
        "Whether this person would be in receipt of the daily living component "
        "of Personal Independence Payment or Adult Disability Payment at the "
        "standard or enhanced rate, Pension Age Disability Payment, or the "
        "care component of Scottish adult Disability Living Allowance at the "
        "highest or middle rate, but for those benefits' hospital in-patient "
        "rules. State Pension Credit Regulations 2002 Sch I para 1(2)(ba) to "
        "(bd) treat such a person as in receipt for the couple head of the "
        "severe disability addition (para 1(1)(b)) only. Unlike para 1(2)(b), "
        "these heads do not by themselves withhold the reg 6(5)(b) double "
        "rate; a carer benefit for either partner, or the other partner's "
        "reliance on para 1(2)(b), still does. PolicyEngine UK's datasets do "
        "not set this input, so it defaults to false."
        " Housing Benefit also reads this fact for the covered GB/NI working-age "
        "couple heads in paragraph 14(5) and the existing GB pension-age head. "
        "Its single-rate cap can apply to either disability hospital group. "
        "Pensioner Council Tax Reduction reads it for the applicant and partner "
        "of a couple, with the same cap "
        "(council_tax_reduction_pensioner_severe_disability_premium). "
        "Housing Benefit's working-age disability premium reads this fact too, for a single "
        "claimant as well as a couple "
        "(housing_benefit_hospital_disability_premium), unless the benefit was "
        "first awarded during the stay and never paid "
        "(disability_benefit_first_awarded_during_hospital_stay). "
        "Working-age Council Tax Reduction in Scotland, Wales, Merton, Kingston "
        "upon Thames, Newham and Westminster reads it for the disability premium, "
        "with the same exception, which leaves out Scotland's own payments in "
        "Scotland from 2023-24 "
        "(council_tax_reduction_working_age_adult_premiums and "
        "council_tax_reduction_premiums), and for a couple's severe disability "
        "premium (council_tax_reduction_severe_disability_premium). "
        "A Council Tax Reduction scheme may not list all four benefits; "
        "disability_benefit_stopped_by_hospital_stay says which one stopped. "
        "A true fact requires the active covered benefit head, jurisdiction "
        "and lawful hospital condition at the annual snapshot; it does not "
        "infer later heads or cessation from admission or zero cash."
    )
    definition_period = YEAR
    default_value = False
    reference = (
        "https://www.legislation.gov.uk/uksi/2002/1792/schedule/I/paragraph/1",
        "https://www.legislation.gov.uk/uksi/2002/1792/regulation/6",
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/3/paragraph/14",
        "https://www.legislation.gov.uk/nisr/2006/405/schedule/4/paragraph/14",
        "https://www.legislation.gov.uk/uksi/2012/2885/schedule/2/paragraph/6",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/2/paragraph/6",
        "https://www.legislation.gov.uk/ssi/2012/319/schedule/1/paragraph/7",
    )
