from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.council_tax_reduction_pensioner import (
    welsh_mixed_age_applicant,
)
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
        "Where a younger Welsh applicant's choice puts the couple in the "
        "working-age scheme, count benefits suspended in hospital for the "
        "couple at the single rate. Pension-age Council Tax Reduction "
        "continues to use its separate premium."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/7/paragraph/11",
        "https://www.legislation.gov.uk/ssi/2021/249/regulation/8",
        "https://www.legislation.gov.uk/ssi/2021/249/schedule/1/paragraph/13",
    )

    def formula(benunit, period, parameters):
        amount = benunit("severe_disability_premium_before_non_dependant_test", period)
        no_non_dependant = ~benunit(
            "has_non_dependant_for_council_tax_reduction_severe_disability_premium",
            period,
        )
        baseline = amount * no_non_dependant
        mixed = benunit.any(welsh_mixed_age_applicant(benunit, period))
        if not mixed.any():
            return baseline
        return where(
            mixed,
            hospital_premium(
                benunit, period, parameters, baseline, welsh_working_age=True
            ),
            baseline,
        )
