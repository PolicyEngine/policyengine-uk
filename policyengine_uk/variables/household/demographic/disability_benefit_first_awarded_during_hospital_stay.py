from policyengine_uk.model_api import *


class disability_benefit_first_awarded_during_hospital_stay(Variable):
    value_type = bool
    entity = Person
    label = "Disability benefit first awarded during the hospital stay"
    documentation = (
        "Whether the disability benefit that a hospital input stands for "
        "(would_receive_aa_or_dla_care_but_for_hospital_stay or "
        "would_receive_pip_adp_padp_or_scottish_adult_dla_but_for_hospital_stay) "
        "was first awarded while this person was already in hospital. A new "
        "award that starts during a stay is not paid until the person leaves "
        "(for Personal Independence Payment, SI 2013/377 regulation 30(2)), so "
        "they have never received it. The disability premium needs a benefit "
        "that they were receiving before the stay stopped it "
        "(housing_benefit_hospital_disability_premium). The severe disability "
        "premium asks only whether they would receive it now, so it does not "
        "read this input. The default is false: the benefit was in payment "
        "before the stay stopped it."
    )
    definition_period = YEAR
    default_value = False
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/3/paragraph/13",
        "https://www.legislation.gov.uk/nisr/2006/405/schedule/4/paragraph/13",
        "https://www.legislation.gov.uk/uksi/2013/377/regulation/30",
    )
