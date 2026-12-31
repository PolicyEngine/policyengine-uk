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
        "The above-cap excess stands for last resort deductions for rent, "
        "service charge and fuel arrears. The model assumes that the excess stays "
        "the same share of the allowance when the allowance changes. SI 2013/380 "
        "Schedule 6 sets the whole deduction by the allowance (5% for each fuel "
        "item, 10% to 20% for rent and service charges), not the part of it that "
        "is above the cap."
    )
    entity = BenUnit
    definition_period = YEAR
    value_type = float

    def formula(benunit, period, parameters):
        return deduction_rate_for_allowance(
            benunit, period, parameters, benunit("uc_standard_allowance", period)
        )


def deduction_rate_for_allowance(benunit, period, parameters, allowance):
    """Apply the cap to cash and percentage debts together. Both the cash
    instalment and the allowance for the period are in annual units."""
    law = parameters(period).gov.dwp.universal_credit.deductions
    calibration_cap = parameters(period).gov.simulation.uc_deductions.calibration_cap
    _, third_share, government_share = deduction_type_shares(
        benunit, period, parameters
    )
    remaining_share = third_share * (not law.abolish.third_party) + government_share * (
        not law.abolish.government
    )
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
    # The excess comes from payments made in March to May 2025, under the 25%
    # cap. DWP's deductions statistics say that only last resort deductions can
    # exceed the cap: then, those for rent, service charge and fuel arrears.
    # Child maintenance joined them for assessment periods starting on or after
    # 30 April 2025, first paid in June 2025.
    #
    # Keeping the excess at the same share of the allowance is an assumption,
    # for fuel as well as for rent. The law sets the whole deduction by the
    # allowance: 5% for each fuel item, 10% to 20% for rent and service charges
    # (SI 2013/380 Sch 6 paras 8(4)(a) and 7(5)). It does not set the part
    # above the cap, which also depends on the other deductions. With a £92
    # advance, a 5% fuel debt and a 25% cap, that part is £12 a month at an
    # allowance of £400 (£92 + £20 - £100) and £4 at £440 (£92 + £22 - £110).
    # Kept at 3% of the allowance, it goes from £12 to £13.20.
    above_cap_excess = max_(latent - calibration_cap, 0)
    return min_(advance_rate + other_rate, law.cap) + above_cap_excess
