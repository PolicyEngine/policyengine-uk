from policyengine_uk.model_api import *


class disability_benefit_first_awarded_during_hospital_stay(Variable):
    value_type = bool
    entity = Person
    label = "Disability benefit first awarded during the hospital stay and never paid"
    documentation = (
        "Whether the disability benefit that a hospital input stands for "
        "(would_receive_aa_or_dla_care_but_for_hospital_stay or "
        "would_receive_pip_adp_padp_or_scottish_adult_dla_but_for_hospital_stay) "
        "was first awarded while this person was already in hospital, and has "
        "never been paid. A new award of Personal Independence Payment, "
        "Attendance Allowance or Disability Living Allowance care that starts "
        "during a stay is not paid until the person leaves (SI 2013/377 "
        "regulation 30(2), SI 1991/2740 regulation 8(3) and SI 1991/2890 "
        "regulation 10(3)). Adult Disability Payment, Pension Age Disability "
        "Payment and Scottish Adult Disability Living Allowance stop only after "
        "28 days in hospital, so an award that starts early in a stay can be "
        "paid first. Leave this false in that case. "
        "Housing Benefit's disability premium needs a benefit "
        "that they were receiving before the stay stopped it "
        "(housing_benefit_hospital_disability_premium). So does the disability "
        "premium in working-age Council Tax Reduction in Scotland, Wales, "
        "Merton, Kingston upon Thames, Newham and Westminster, "
        "for Attendance Allowance, Disability Living Allowance and Personal "
        "Independence Payment "
        "(council_tax_reduction_working_age_adult_premiums and "
        "council_tax_reduction_premiums). Scotland's "
        "scheme does not ask it of Scotland's own payments, so from 2023-24 a "
        "first award on the second of those inputs still counts there, unless "
        "disability_benefit_stopped_by_hospital_stay says that it was Personal "
        "Independence Payment. "
        "The severe disability "
        "premium asks only whether they would receive it now, so it does not "
        "read this input. The default is false: the benefit was in payment "
        "before the stay stopped it."
    )
    definition_period = YEAR
    default_value = False
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/3/paragraph/13",
        "https://www.legislation.gov.uk/nisr/2006/405/schedule/4/paragraph/13",
        "https://www.legislation.gov.uk/ssi/2021/249/schedule/1/paragraph/12",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/7/paragraph/10",
        "https://www.legislation.gov.uk/uksi/2013/377/regulation/30",
        "https://www.legislation.gov.uk/uksi/1991/2740/regulation/8",
        "https://www.legislation.gov.uk/uksi/1991/2890/regulation/10",
        "https://www.legislation.gov.uk/ssi/2022/54/regulation/28",
    )
