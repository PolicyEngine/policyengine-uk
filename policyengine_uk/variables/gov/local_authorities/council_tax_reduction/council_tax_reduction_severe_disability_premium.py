from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.council_tax_reduction_pensioner_severe_disability_premium import (
    hospital_premium,
)


class council_tax_reduction_severe_disability_premium(Variable):
    value_type = float
    entity = BenUnit
    label = "Working-age CTR severe disability premium"
    documentation = (
        "The shared legacy premium's amount before its non-dependant test, "
        "with the Council Tax Reduction-specific family test applied. This "
        "allows either direction of a difference between the Universal Credit "
        "and Child Benefit young-person definitions. The test retains the "
        "existing classification for looked-after residents and other benefit "
        "units; see has_non_dependant_for_council_tax_reduction_severe_disability_premium. "
        "In Scotland and Wales, severe_disability_premium_before_non_dependant_test "
        "uses actual receipt. This variable also counts a benefit either partner "
        "would receive but for a hospital stay exceeding 28 days. Unlike the "
        "ordinary premium for Attendance Allowance, Disability Living Allowance "
        "and PIP, this test does not require earlier payment. A couple "
        "who need this rule get one single rate unless both have a qualifying "
        "carer or a resident bars the premium. Pensioner claims are separate."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/7/paragraph/11",
        "https://www.legislation.gov.uk/ssi/2012/303/schedule/1/paragraph/11",
        "https://www.legislation.gov.uk/ssi/2021/249/regulation/8",
        "https://www.legislation.gov.uk/ssi/2021/249/schedule/1/paragraph/13",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/7/paragraph/17",
        "https://www.legislation.gov.uk/ssi/2012/303/schedule/1/paragraph/17",
        "https://www.legislation.gov.uk/ssi/2021/249/schedule/1/paragraph/17",
    )

    def formula(benunit, period, parameters):
        amount = benunit("severe_disability_premium_before_non_dependant_test", period)
        no_non_dependant = ~benunit(
            "has_non_dependant_for_council_tax_reduction_severe_disability_premium",
            period,
        )
        baseline = amount * no_non_dependant
        return hospital_premium(benunit, period, parameters, baseline, working_age=True)
