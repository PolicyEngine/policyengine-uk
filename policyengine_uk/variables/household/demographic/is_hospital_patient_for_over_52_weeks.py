from policyengine_uk.model_api import *


class is_hospital_patient_for_over_52_weeks(Variable):
    value_type = bool
    entity = Person
    label = "Hospital patient for more than 52 weeks"
    documentation = (
        "Whether this person is listed in the household but is away as an "
        "in-patient in a hospital or similar institution, and has been one "
        "for more than 52 weeks. Add together stays separated by 28 days or "
        "less. Set it for a non-dependant, such as an adult son or daughter, "
        "not for the claimant or partner. No benefit is reduced for this "
        "person as a non-dependant: Housing Benefit, the national Council Tax "
        "Reduction schemes and the local schemes in the model (Kingston upon "
        "Thames, Merton, Newham, Oxford and Westminster) make no deduction, "
        "and Universal Credit takes no housing cost contribution. The person "
        "also has no bedroom in the Housing Benefit and Universal Credit size "
        "criteria, because they no longer live in the home. The severe "
        "disability premiums and additions still count them as a resident. "
        "The value holds for the whole year. Any income entered for the "
        "person still counts in household income. It is false unless supplied."
    )
    definition_period = YEAR
    default_value = False
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/7",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/74",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/55",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/72",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/53",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/9",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/11",
        "https://www.legislation.gov.uk/uksi/2012/2885/schedule/1/paragraph/8",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/1/paragraph/3",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/6/paragraph/5",
        "https://www.legislation.gov.uk/ssi/2012/319/regulation/48",
        "https://www.legislation.gov.uk/ssi/2021/249/regulation/90",
    )
