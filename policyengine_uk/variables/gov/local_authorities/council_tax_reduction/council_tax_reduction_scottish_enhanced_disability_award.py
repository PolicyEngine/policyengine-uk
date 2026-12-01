from policyengine_uk.model_api import *


class ScottishEnhancedDisabilityAward(Enum):
    NONE = "No additional qualifying award"
    DLA_HIGHEST_SUSPENDED = (
        "Highest-rate DLA care suspended or abated during hospitalisation"
    )
    PIP_ENHANCED_SUSPENDED = (
        "Enhanced-rate PIP daily living suspended or abated during hospitalisation"
    )
    AA_HOSPITAL = "Attendance Allowance payable but for hospitalisation"
    CDP_HIGHEST = "Highest-rate Child Disability Payment care payable"
    ADP_ENHANCED = "Enhanced-rate Adult Disability Payment daily living payable or withheld during hospitalisation"
    PADP = "Pension Age Disability Payment payable"
    PADP_HOSPITAL = "Pension Age Disability Payment payable but for hospitalisation"
    SADLA_HIGHEST = "Highest-rate Scottish Adult Disability Living Allowance care payable or withheld during hospitalisation"


class council_tax_reduction_scottish_enhanced_disability_award(Variable):
    value_type = Enum
    possible_values = ScottishEnhancedDisabilityAward
    default_value = ScottishEnhancedDisabilityAward.NONE
    entity = Person
    definition_period = YEAR
    label = (
        "Additional award for the Scottish working-age CTR enhanced disability premium"
    )
    documentation = (
        "An award or underlying entitlement that qualifies for the Scottish "
        "working-age Council Tax Reduction enhanced disability premium. This "
        "input supplements the Disability Living Allowance, Personal "
        "Independence Payment, Attendance Allowance and Armed Forces "
        "Independence Payment amounts the model already reads. For unpaid awards, "
        "supply the status only when the suspension or hospital rule in "
        "Schedule 1 paragraph 14 preserves entitlement."
    )
    reference = (
        "https://www.legislation.gov.uk/ssi/2012/303/schedule/1/paragraph/12/2022-03-31",
        "https://www.legislation.gov.uk/ssi/2021/249/schedule/1/paragraph/14",
    )
