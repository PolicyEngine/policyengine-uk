from policyengine_uk.model_api import *
from policyengine_uk.utils.uc_award_periods import (
    averaged_over_the_year,
    beside_a_carer,
)


class child_tax_credit(Variable):
    value_type = float
    entity = BenUnit
    label = "Child Tax Credit"
    definition_period = YEAR
    unit = GBP
    defined_for = "would_claim_CTC"

    def formula(benunit, period, parameters):
        # A carer's Universal Credit for some months of 2021-22 opens or ends
        # Pension Credit, and with it the award without an income test, in those
        # months only (TCA 2002 s.7(2); SI 2002/2008 reg 4(1)).
        award = benunit("ctc_entitlement", period)
        return averaged_over_the_year(
            benunit,
            period,
            parameters,
            "child_tax_credit",
            award,
            concerns=lambda: beside_a_carer(benunit, period, award),
        )
