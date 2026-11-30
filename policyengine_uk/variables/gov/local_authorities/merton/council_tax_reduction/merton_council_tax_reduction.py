import numpy as np

from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction._legacy import (
    applicant_has_universal_credit,
    legacy_council_tax_reduction,
)
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.config import (
    is_merton_working_age,
)


class merton_council_tax_reduction(Variable):
    value_type = float
    entity = BenUnit
    label = "Merton Council Tax Reduction"
    definition_period = YEAR
    unit = GBP
    reference = "https://www.merton.gov.uk/sites/default/files/2026-03/Council%20Tax%20Reduction%20Scheme%20L%20B%20Merton%202026-27.pdf"

    def formula(benunit, period, parameters):
        ctr = parameters(period).gov.local_authorities.merton.council_tax_reduction
        local_authority = benunit.household("local_authority", period)
        country = benunit.household("country", period)
        has_pensioner = benunit("council_tax_reduction_pensioner", period)
        working_age = is_merton_working_age(local_authority, country, has_pensioner)
        # Paragraph 72 counts £1 per weekly step. Paragraph 37 uses
        # Universal Credit's income assessment, including its own yield.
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
            "merton_council_tax_reduction_non_dep_deductions",
            additional_applicable_income=where(
                has_uc_award, 0, weekly_tariff_income * WEEKS_IN_YEAR
            ),
        )
