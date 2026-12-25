from policyengine_uk.model_api import *


class would_be_cared_for_by_carer_benefit_recipient_but_for_hospital_stay(Variable):
    value_type = bool
    entity = Person
    label = "Would be cared for by a carer benefit recipient but for a hospital stay"
    documentation = (
        "Whether someone would be entitled to and in receipt of Carer's "
        "Allowance or Carer Support Payment, or would have a Universal Credit "
        "award including the carer element, in respect of caring for this "
        "person, solely but for this person being a hospital patient for more "
        "than 28 days. The caller must establish the counterfactual entitlement, "
        "receipt or award, patient attribution and hospital condition for the "
        "modelled year. This adjudicated fact is not inferred from zero actual "
        "receipt, care hours or a disability-benefit hospital flag. It is used "
        "only for couples, by Housing Benefit (Great Britain pension-age "
        "Schedule 3 paragraph 6(7)(b), GB working-age Schedule 3 paragraph "
        "14(5)(b) and NI working-age Schedule 4 paragraph 14(5)(b)), by "
        "pensioner Council Tax Reduction in England, Wales and Scotland "
        "(council_tax_reduction_pensioner_severe_disability_premium), and by "
        "working-age Council Tax Reduction in Scotland, Wales, Merton, Kingston "
        "upon Thames, Newham and Westminster "
        "(council_tax_reduction_severe_disability_premium). A Council Tax "
        "Reduction scheme may not list all three benefits; "
        "carer_benefit_for_caring_for_this_person says which one stopped. The caller "
        "must establish a carer head active for that jurisdiction and year, "
        "including any conditional UC commencement; no later head is "
        "automatically backdated. Actual carer-benefit receipt and shared "
        "attribution remain unchanged. Pensioner Council Tax Reduction excludes "
        "the patient when it infers whom a paid carer cares for, and so do those "
        "working-age schemes. This annual "
        "snapshot does not calculate hospital duration or within-year changes "
        "and defaults to false."
    )
    definition_period = YEAR
    default_value = False
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/214/schedule/3/paragraph/6",
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/3/paragraph/14",
        "https://www.legislation.gov.uk/nisr/2006/405/schedule/4/paragraph/14",
        "https://www.legislation.gov.uk/uksi/2012/2885/schedule/2/paragraph/6",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/2/paragraph/6",
        "https://www.legislation.gov.uk/ssi/2012/319/schedule/1/paragraph/7",
        "https://www.legislation.gov.uk/ssi/2021/249/schedule/1/paragraph/13",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/7/paragraph/11",
    )
