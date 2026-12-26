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
    is_newham_area,
    is_newham_working_age,
)


class newham_council_tax_reduction(Variable):
    value_type = float
    entity = BenUnit
    label = "Newham Council Tax Reduction"
    definition_period = YEAR
    unit = GBP

    def formula(benunit, period, parameters):
        ctr = parameters(period).gov.local_authorities.newham.council_tax_reduction
        household = benunit.household
        working_age = is_newham_working_age(
            household("local_authority", period),
            household("country", period),
            benunit("council_tax_reduction_pensioner", period),
        )
        # Paragraph 72 treats capital as a weekly income. It adds nothing to a
        # paid claim from April 2025, when the capital limit fell to the
        # threshold. For an applicant with an award of Universal Credit the
        # model uses the Secretary of State's figure for income instead, which
        # has its own yield from capital. Paragraph 37 says so in the 2017
        # scheme and later ones. In the 2013 and 2014 schemes, before the
        # model's first year, it counted the award less any housing element.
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
            "newham_council_tax_reduction_non_dep_deductions",
            additional_applicable_income=where(
                has_uc_award,
                0,
                weekly_tariff_income * WEEKS_IN_YEAR,
            ),
            disregards_universal_credit_capital=(
                ctr.means_test.disregards_universal_credit_applicants_capital
            ),
        )
        return average_over_periods(
            benunit,
            period,
            parameters,
            "newham_council_tax_reduction",
            is_newham_area,
            reduction,
        )
