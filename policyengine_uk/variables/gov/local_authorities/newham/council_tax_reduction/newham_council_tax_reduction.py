from policyengine_uk.model_api import *
import numpy as np
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction._legacy import (
    applicant_has_universal_credit,
    legacy_council_tax_reduction,
)
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.config import (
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
        # model uses the Secretary of State's figure for income instead
        # (paragraph 37), which has its own yield from capital.
        has_uc_award = applicant_has_universal_credit(benunit, period)
        capital = benunit("council_tax_reduction_assessable_capital", period)
        weekly_tariff_income = np.ceil(
            max_(0, capital - ctr.means_test.tariff_income_threshold)
            / ctr.means_test.tariff_income_step
        )
        return legacy_council_tax_reduction(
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
        )
