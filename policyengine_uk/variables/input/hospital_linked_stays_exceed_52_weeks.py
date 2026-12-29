from policyengine_uk.model_api import *


class hospital_linked_stays_exceed_52_weeks(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    default_value = False
    label = "Linked hospital stays exceed 52 weeks"
    documentation = (
        "Enter for each year in which a non-dependant is away as an inpatient "
        "and their current and earlier stays total more than 364 inpatient "
        "days. Count back only across gaps of 28 days or less. Exclude the "
        "days between stays. This exempts the patient from Housing Benefit "
        "and applicable Council Tax Reduction deductions. It does not change "
        "residence, bedrooms or Universal Credit. For one unbroken stay over "
        "52 weeks use is_hospital_patient_for_over_52_weeks."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/74",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/55",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/72",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/53",
        "https://www.legislation.gov.uk/uksi/2012/2885/schedule/1/paragraph/8",
        "https://www.legislation.gov.uk/ssi/2012/319/regulation/48",
        "https://www.legislation.gov.uk/ssi/2021/249/regulation/90",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/1/paragraph/3",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/6/paragraph/5",
    )
