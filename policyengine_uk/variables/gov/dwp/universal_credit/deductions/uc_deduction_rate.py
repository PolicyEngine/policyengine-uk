from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.universal_credit.deductions._deduction_amounts import (
    assigned_latent_deduction_rate,
    deduction_type_shares,
    estimated_advance_repayment_amount,
)


class uc_deduction_rate(Variable):
    label = "UC deduction rate"
    documentation = (
        "Deductions as a fraction of the current Universal Credit standard allowance, "
        "after removing abolished ordinary debt types and applying the cap. "
        "Advance demand is held in cash through an allowance reform; the rate "
        "therefore adjusts when the allowance changes. The latent rate counts "
        "only where uc_has_deduction is true, whether the formula computes it "
        "or a dataset or situation supplies it. An explicitly supplied "
        "advance amount, or an explicitly supplied rate here, describes a "
        "known deduction and applies whatever the flag says. An explicitly "
        "supplied rate retains its existing precedence in the final award. "
        "The above-cap excess stays a share of the allowance, because it stands "
        "for last resort deductions for rent, service charge and fuel arrears. "
        "SI 2013/380 Schedule 6 fixes each fuel deduction at 5% of the allowance "
        "and keeps rent and service charge deductions between 10% and 20% of it. "
        "The model assumes that a family's share stays the same when the "
        "allowance changes."
    )
    entity = BenUnit
    definition_period = YEAR
    value_type = float

    def formula(benunit, period, parameters):
        law = parameters(period).gov.dwp.universal_credit.deductions
        calibration_cap = parameters(
            period
        ).gov.simulation.uc_deductions.calibration_cap
        _, third_share, government_share = deduction_type_shares(
            benunit, period, parameters
        )
        remaining_share = third_share * (
            not law.abolish.third_party
        ) + government_share * (not law.abolish.government)
        allowance = benunit("uc_standard_allowance", period)
        latent = assigned_latent_deduction_rate(benunit, period)
        other_rate = min_(latent, calibration_cap) * remaining_share
        advance = benunit("uc_advance_repayment_amount", period)
        # A partially supplied input array contains -1 for omitted units.
        # Resolve those units independently, retaining explicitly supplied zero.
        advance = where(
            advance >= 0,
            advance,
            estimated_advance_repayment_amount(benunit, period, parameters),
        )
        if law.abolish.advance:
            advance = 0
        advance_rate = np.divide(
            max_(advance, 0),
            allowance,
            out=np.zeros_like(allowance),
            where=allowance > 0,
        )
        # The excess comes from months under the 25% cap, when only last resort
        # deductions could exceed it. The law limits them to shares of the
        # standard allowance: 5% for each fuel debt, and from 10% to 20% for
        # rent and service charges (SI 2013/380 Sch 6 paras 8(4)(a) and 7(5)).
        # So the excess stays a rate; within 10% to 20%, keeping the same rate
        # is an assumption. Child maintenance is a fixed sum (Sch 7), but it could
        # exceed the cap only from 30 April 2025, after those months.
        above_cap_excess = max_(latent - calibration_cap, 0)
        return min_(advance_rate + other_rate, law.cap) + above_cap_excess
