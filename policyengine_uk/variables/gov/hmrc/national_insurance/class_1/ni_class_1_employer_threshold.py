from policyengine_uk.model_api import *
from policyengine_uk.utils.employer_ni import secondary_class_1_threshold


class ni_class_1_employer_threshold(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    label = "Annual threshold above which the employer pays Class 1 NI"
    unit = GBP
    reference = [
        "https://www.legislation.gov.uk/ukpga/2022/9/section/1",
        "https://www.legislation.gov.uk/ukpga/2022/9/section/6",
        "https://www.legislation.gov.uk/ukpga/2022/9/section/8",
    ]

    def formula(person, period, parameters):
        class_1 = parameters(period).gov.hmrc.national_insurance.class_1
        thresholds = class_1.thresholds
        # Sections 1(1)(c) and 6(1)(d) allow alternative elections.
        # Assume the employer chooses the most favourable available rate.
        veteran = person("claims_veteran_employer_ni_relief", period)
        site = person("claims_special_tax_site_employer_ni_relief", period)
        return max_(
            secondary_class_1_threshold(person, period, class_1),
            max_(
                veteran * thresholds.veteran_upper_secondary_threshold,
                site * thresholds.special_tax_site_upper_secondary_threshold,
            ),
        )
