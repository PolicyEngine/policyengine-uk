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
        "Independence Payment, and so do Kingston upon Thames, Newham and "
        "Westminster at working age. Merton lists all four for the disability "
        "premium and only Personal Independence Payment for the severe "
        "disability premium. This input has no effect unless that one is "
        "true. It does not affect Housing Benefit or Pension Credit, which "
        "list all four. If it is not stated, the model takes the benefit to be "
        "one that the household's scheme lists. "
        "In Merton that is Personal Independence Payment, so say it where another "
        "payment stopped. "
        "council_tax_reduction_pensioner_severe_disability_premium, "
        "council_tax_reduction_severe_disability_premium, "
        "council_tax_reduction_working_age_adult_premiums and "
        "council_tax_reduction_premiums read it."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2012/2885/schedule/2/paragraph/6",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/2/paragraph/6",
        "https://www.legislation.gov.uk/ssi/2012/319/schedule/1/paragraph/7",
        "https://www.legislation.gov.uk/ssi/2021/249/schedule/1/paragraph/12",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/7/paragraph/10",
        "https://www.merton.gov.uk/sites/default/files/2026-03/Council%20Tax%20Reduction%20Scheme%20L%20B%20Merton%202026-27.pdf",
    )
