"""Split a Universal Credit award's reductions between debt deductions and
the benefit cap.

uc_deductions and uc_benefit_cap_reduction_after_floor both call this, so
they agree by construction, and neither reads the other, which keeps the
graph acyclic.
"""

from policyengine_uk.model_api import *
from policyengine_uk.utils.benefit_cap import uc_cap_exempt_share
from policyengine_uk.utils.uc_september import period_total
from policyengine_uk.variables.gov.dwp.universal_credit._assessment_periods import (
    adds_up,
    allowance_adjustment_by_period,
    awards_by_period,
    benefit_cap_reductions_by_period,
    nearest_penny,
    spread_over_awards,
    supplied,
)
from policyengine_uk.variables.gov.dwp.universal_credit.deductions.uc_deduction_rate import (
    deduction_rate_for_allowance,
)


def allocate_uc_reductions(
    pre_cap_award,
    gross_cap_reduction,
    deduction_demand,
    max_reduction,
    minimum_payable,
    grace_period_share=0,
):
    """Return (deductions, applied cap reduction) for each benefit unit.

    pre_cap_award: universal_credit_pre_benefit_cap.
    gross_cap_reduction: uc_benefit_cap_reduction, the regulation 81 amount
        of SI 2013/376. uc_has_deduction reads it too, so it is never
        floored; benefit_cap_reduction reads the applied amount returned
        here.
    deduction_demand: the deduction rate times the standard allowance,
        before the one-penny rule.
    max_reduction: uc_maximum_reduction, infinite when no protected floor is
        in force (current law).
    minimum_payable: the one-penny rule of Schedule 6 paragraph 3(1)(a) of
        SI 2013/380, annualised.
    grace_period_share: the share of the year in which a grace period lifts
        the cap (regulation 82(1)(b)) or Guardian's Allowance exempts
        the claimant (regulation 83). The other amounts are a whole year's,
        except the cap reduction in Northern Ireland's first year (2016-17),
        which is already a part year's.

    Current law: regulation 81 reduces the award by the cap first, and
    deductions come out of what is left, leaving at least a penny payable
    (main's operations, in main's order). The applied cap reduction is the
    award actually lost, so it is bounded by the award; the gross reduction
    can exceed it.

    Under a protected floor nothing changes unless that split takes more
    than the floor allowance. Where it does, deductions are met first from
    the protected award, up to the allowance, and the cap reduction takes
    whatever allowance is left. Working from the deduction demand rather
    than the current-law deduction matters for heavily capped awards: there
    the penny rule had already squeezed the deduction under the gross cap,
    but the floor removes most of that cap.

    A grace period splits the year into months with the cap and months
    without it. Each part has its share of a whole year's split at its own
    cap reduction, so an award, the penny rule and a floor in one part do not
    offset the other.
    """
    floor_active = np.isfinite(max_reduction)

    # Current law.
    award = max_(pre_cap_award - gross_cap_reduction, 0)
    deductions = min_(deduction_demand, max_(award - minimum_payable, 0))
    cap_reduction = min_(gross_cap_reduction, max_(pre_cap_award - deductions, 0))

    # Protected floor binding: deductions first, the cap reduction absorbs.
    binds = floor_active & (cap_reduction + deductions > max_reduction)
    floor_deductions = min_(
        min_(deduction_demand, max_reduction),
        max_(pre_cap_award - minimum_payable, 0),
    )
    penny = where(floor_deductions > 0, minimum_payable, 0)
    floor_cap_reduction = min_(
        min_(gross_cap_reduction, max_(max_reduction - floor_deductions, 0)),
        max_(pre_cap_award - floor_deductions - penny, 0),
    )
    deductions = where(binds, floor_deductions, deductions)
    cap_reduction = where(binds, floor_cap_reduction, cap_reduction)
    if not np.any(grace_period_share > 0):
        return deductions, cap_reduction

    uncapped_deductions, _ = allocate_uc_reductions(
        pre_cap_award,
        np.zeros_like(gross_cap_reduction),
        deduction_demand,
        max_reduction,
        minimum_payable,
    )
    capped_share = 1 - grace_period_share
    return (
        capped_share * deductions + grace_period_share * uncapped_deductions,
        capped_share * cap_reduction,
    )


def _deduction_demand(benunit, period, parameters, allowance_adjustment=0):
    allowance = benunit("uc_standard_allowance", period) + allowance_adjustment
    rate = benunit("uc_deduction_rate", period)
    # A final rate entered by the caller is a percentage throughout.
    # Otherwise keep advance instalments fixed as the allowance changes.
    if np.any(allowance_adjustment) and not supplied(
        benunit, period, ["uc_deduction_rate"]
    ):
        rate = deduction_rate_for_allowance(benunit, period, parameters, allowance)
    # No debt is repaid from an award only a reform creates
    # (uc_award_carries_deductions), whatever the rate, supplied or not.
    return rate * allowance * benunit("uc_award_carries_deductions", period)


def uc_reductions_by_period(benunit, period, parameters, *, apply_grace=True):
    """For families with student income or a disabled child's addition for a
    part of the year: whether their awards in the twelve assessment periods add
    up to the year's, and in each period the award before the cap, the
    deductions and the cap reduction applied. None if nobody has either.

    Where a caller or a reform fixes another cap reduction for the year, that
    is shared out in proportion to the awards.
    Debts still come only out of the periods that have an award. Scotland
    needs the capped amounts before weighting them by the grace share."""
    by_period = awards_by_period(benunit, period, parameters)
    if by_period is None:
        return None
    p = parameters(period).gov.dwp.universal_credit.deductions
    known, awards = by_period
    cap_reduction = benunit("uc_benefit_cap_reduction", period)
    capped = benefit_cap_reductions_by_period(benunit, period, awards)
    capped = where(
        adds_up(capped, cap_reduction, benunit, period),
        capped,
        spread_over_awards(benunit, period, cap_reduction, awards),
    )
    adjustment = allowance_adjustment_by_period(benunit, period, parameters)
    deductions, cap_reductions = allocate_uc_reductions(
        awards,
        capped,
        # SI 2013/380 Sch 6 para 1(2), before the penny floor.
        nearest_penny(
            _deduction_demand(benunit, period, parameters, adjustment) / MONTHS_IN_YEAR
        ),
        benunit("uc_maximum_reduction", period) / MONTHS_IN_YEAR,
        p.minimum_payable,
        # The entry counts the months of a grace period and doesn't say which
        # they are, so each period has the year's share of it.
        uc_cap_exempt_share(benunit, period, parameters) if apply_grace else 0,
    )
    return known, awards, deductions, cap_reductions


def uc_reductions(benunit, period, parameters, *, apply_grace=True):
    """The year's (deductions, applied cap reduction). A family with student
    income, or with a disabled child's addition for a part of the year, can have
    an award in some assessment periods only, and debts come out of those, so
    its reductions are worked out in each and added up.
    ``apply_grace`` as in uc_reductions_by_period."""
    p = parameters(period).gov.dwp.universal_credit.deductions
    deductions, cap_reduction = allocate_uc_reductions(
        benunit("universal_credit_pre_benefit_cap", period),
        benunit("uc_benefit_cap_reduction", period),
        _deduction_demand(benunit, period, parameters),
        benunit("uc_maximum_reduction", period),
        p.minimum_payable * MONTHS_IN_YEAR,
        uc_cap_exempt_share(benunit, period, parameters) if apply_grace else 0,
    )
    by_period = uc_reductions_by_period(
        benunit, period, parameters, apply_grace=apply_grace
    )
    if by_period is None:
        return deductions, cap_reduction
    known, _, period_deductions, period_cap_reductions = by_period
    return (
        where(known, period_total(benunit, period, period_deductions), deductions),
        where(
            known, period_total(benunit, period, period_cap_reductions), cap_reduction
        ),
    )
