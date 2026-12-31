from policyengine_uk.model_api import *
from policyengine_uk.utils.employer_ni import secondary_class_1_threshold


class ni_class_1_employer_threshold(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    label = "Annual threshold above which the employer pays Class 1 NI"
    documentation = (
        "The threshold at the age that age gives for the year. "
        "ni_class_1_employer tests the age on each payday, so in the year of a "
        "16th, 21st or 25th birthday its charge can use two thresholds."
    )
    unit = GBP
    reference = [
        "https://www.legislation.gov.uk/ukpga/2022/9/section/1",
        "https://www.legislation.gov.uk/ukpga/2022/9/section/6",
        "https://www.legislation.gov.uk/ukpga/2022/9/section/8",
    ]

    def formula(person, period, parameters):
        class_1 = parameters(period).gov.hmrc.national_insurance.class_1
        return secondary_class_1_threshold(person, period, class_1)
