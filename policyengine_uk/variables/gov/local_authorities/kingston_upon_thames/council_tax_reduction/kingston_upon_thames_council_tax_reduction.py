from policyengine_uk.model_api import *
from policyengine_uk.utils.tariff_income import tariff_steps
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction._legacy import (
    applicant_has_universal_credit,
    legacy_council_tax_reduction,
)
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction._student_income_periods import (
    average_over_periods,
)
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.config import (
    is_kingston_upon_thames_area,
    is_kingston_upon_thames_working_age,
)


class kingston_upon_thames_council_tax_reduction(Variable):
    value_type = float
    entity = BenUnit
    label = "Kingston upon Thames Council Tax Reduction"
    definition_period = YEAR
    unit = GBP

    def formula(benunit, period, parameters):
        ctr = parameters(
            period
        ).gov.local_authorities.kingston_upon_thames.council_tax_reduction
        household = benunit.household
        working_age = is_kingston_upon_thames_working_age(
            household("local_authority", period),
            household("country", period),
            benunit("council_tax_reduction_pensioner", period),
        )
        has_uc_award = applicant_has_universal_credit(benunit, period)
        capital = benunit("council_tax_reduction_assessable_capital", period)
        weekly_tariff_income = tariff_steps(
            max_(0, capital - ctr.means_test.tariff_income_threshold),
            ctr.means_test.tariff_income_step,
        )
        reduction = legacy_council_tax_reduction(
            benunit,
            period,
            ctr,
            working_age,
            "kingston_upon_thames_council_tax_reduction_non_dep_deductions",
            additional_applicable_income=where(
                has_uc_award,
                0,
                weekly_tariff_income * WEEKS_IN_YEAR,
            ),
        )
        return average_over_periods(
            benunit,
            period,
            parameters,
            "kingston_upon_thames_council_tax_reduction",
            is_kingston_upon_thames_area,
            reduction,
        )
