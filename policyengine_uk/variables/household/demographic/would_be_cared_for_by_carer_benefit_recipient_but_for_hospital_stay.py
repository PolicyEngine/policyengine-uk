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
        "only for the couple head of the Great Britain pension-age Housing "
        "Benefit severe disability premium, under Sch 3 para 6(7)(b). It does "
        "not change actual carer-benefit receipt or attribution. This annual "
        "snapshot does not calculate hospital duration or within-year changes "
        "and defaults to false."
    )
    definition_period = YEAR
    default_value = False
    reference = "https://www.legislation.gov.uk/uksi/2006/214/schedule/3/paragraph/6"
