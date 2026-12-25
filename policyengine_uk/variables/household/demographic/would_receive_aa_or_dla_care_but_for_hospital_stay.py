from policyengine_uk.model_api import *


class would_receive_aa_or_dla_care_but_for_hospital_stay(Variable):
    value_type = bool
    entity = Person
    label = "Would receive Attendance Allowance or DLA care but for a hospital stay"
    documentation = (
        "Whether this person would be in receipt of Attendance Allowance, or "
        "the care component of Disability Living Allowance at the highest or "
        "middle rate, but for being a hospital patient for more than 28 days. "
        "State Pension Credit Regulations 2002 Sch I para 1(2)(b) treats such "
        "a person as in receipt for the couple head of the severe disability "
        "addition (para 1(1)(b)) only. Where a partner meets that head only "
        "through this rule, reg 6(5)(b) withholds the double rate. "
        "PolicyEngine UK's datasets do not set this input, so it defaults to "
        "false."
        " Housing Benefit also reads this fact for the covered GB/NI working-age "
        "couple heads in paragraph 14(5) and the existing GB pension-age head. "
        "Its single-rate cap can apply to either disability hospital group. "
        "Pensioner Council Tax Reduction reads it for the applicant and partner "
        "of a couple, with the same cap "
        "(council_tax_reduction_pensioner_severe_disability_premium). "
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
