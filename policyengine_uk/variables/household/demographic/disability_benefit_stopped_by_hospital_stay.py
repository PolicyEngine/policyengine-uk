from policyengine_uk.model_api import *


class DisabilityBenefitStoppedByHospitalStay(Enum):
    NOT_STATED = "Not stated"
    PERSONAL_INDEPENDENCE_PAYMENT = "Personal Independence Payment daily living"
    ADULT_DISABILITY_PAYMENT = "Adult Disability Payment daily living"
    PENSION_AGE_DISABILITY_PAYMENT = "Pension Age Disability Payment"
    SCOTTISH_ADULT_DISABILITY_LIVING_ALLOWANCE = (
        "Scottish Adult Disability Living Allowance care"
    )


class disability_benefit_stopped_by_hospital_stay(Variable):
    value_type = Enum
    possible_values = DisabilityBenefitStoppedByHospitalStay
    default_value = DisabilityBenefitStoppedByHospitalStay.NOT_STATED
    entity = Person
    label = "Disability benefit that a hospital stay stopped"
    documentation = (
        "Which benefit "
        "would_receive_pip_adp_padp_or_scottish_adult_dla_but_for_hospital_stay "
        "stands for. That input covers four benefits, and Council Tax Reduction "
        "schemes do not all list the same ones: Wales lists only Personal "
        "Independence Payment. This input has no effect unless that one is "
        "true. It does not affect Housing Benefit or Pension Credit, which "
        "list all four. If it is not stated, the model takes the benefit to be "
        "one that the household's scheme lists. "
        "council_tax_reduction_pensioner_severe_disability_premium reads it, "
        "and so does council_tax_reduction_severe_disability_premium in "
        "Scotland and Wales."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2012/2885/schedule/2/paragraph/6",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/2/paragraph/6",
        "https://www.legislation.gov.uk/ssi/2012/319/schedule/1/paragraph/7",
    )
