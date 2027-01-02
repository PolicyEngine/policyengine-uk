from policyengine_uk.model_api import *
from policyengine_uk.utils.benefit_cap import uc_cap_exempt_share
from policyengine_uk.utils.uc_september import (
    APRIL_TO_AUGUST,
    period_total,
    september_parts,
)
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.config import (
    is_scotland_scheme,
)
from policyengine_uk.variables.gov.dwp.universal_credit._assessment_periods import (
    childcare_rounding,
    disabled_child_adjustment,
    element_adjustment,
    spread_over_awards,
)
from policyengine_uk.variables.gov.dwp.universal_credit.deductions._reduction_allocation import (
    uc_reductions,
    uc_reductions_by_period,
)


def counted_elements(benunit, period):
    """The child element with its additions, and the childcare element."""
    additions = add(
        benunit,
        period,
        [
            "uc_individual_disabled_child_element",
            "uc_individual_severely_disabled_child_element",
        ],
    )
    return (
        benunit("uc_child_element", period)
        + additions
        + benunit("uc_childcare_element", period)
    )


def monthly_elements(benunit, period, parameters):
    """The same elements in each assessment period. A disabled child's addition
    can hold in some months only, and a child can leave school in September."""

    def elements(group):
        amounts = counted_elements(group, period)
        change = element_adjustment(group, period, parameters)
        if change is not None:
            amounts = amounts + change
        disability = disabled_child_adjustment(group, period, parameters)
        if disability is not None:
            amounts = amounts + childcare_rounding(
                group, period, parameters, disability
            )
        return np.broadcast_to(amounts, (MONTHS_IN_YEAR, group.count)) / MONTHS_IN_YEAR

    parts = september_parts(benunit, period, elements)
    if parts is None:
        return elements(benunit)
    early, late = parts
    return np.concatenate((early[:APRIL_TO_AUGUST], late[APRIL_TO_AUGUST:]))


def counted_with_and_without_cap(elements, counted, award, before, reduction, share):
    """``counted``, or where the elements lie between the award with the cap
    and without it, each kind of month on its own (reg 57(2)(d)).

    ``before`` and ``reduction`` are the award before the cap and what the cap
    takes from it in a month with the cap. ``share`` is the share of months
    without it. Both awards are scaled to the ``award`` that is paid."""
    average = before - (1 - share) * reduction
    scale = award / where(average > 0, average, 1)
    capped = scale * (before - reduction)
    between = (average > 0) & (capped < elements) & (elements < scale * before)
    return where(between, (1 - share) * capped + share * elements, counted)


class council_tax_reduction_relevant_universal_credit_payments(Variable):
    value_type = float
    entity = BenUnit
    label = "Relevant Universal Credit payments for Scottish council tax reduction"
    documentation = (
        "The part of a Universal Credit award that Scotland's working-age "
        "council tax reduction scheme counts as income: the child element, "
        "including the disabled child additions, plus the childcare costs "
        "element, or the whole award if lower. An award with no child element "
        "counts nothing. The standard allowance and the housing, carer and "
        "limited capability elements are never income. The benefit cap "
        "can lower the award in some months only (a grace period, weeks of "
        "Guardian's Allowance). The elements are then compared with each kind "
        "of award. Student income can end the award in some assessment periods "
        "only, and a disabled child's addition can hold in some only. For these "
        "families each period's elements are compared with its award."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/ssi/2021/249/regulation/57"

    def formula(benunit, period, parameters):
        award = benunit(
            "council_tax_reduction_working_age_universal_credit_award", period
        )
        has_child_element = benunit("uc_child_element", period) > 0
        elements = counted_elements(benunit, period)
        counted = min_(elements, award)
        share = uc_cap_exempt_share(benunit, period, parameters)
        scotland = parameters(period).gov.local_authorities.scotland
        split = (
            is_scotland_scheme(benunit.household("country", period))
            & scotland.council_tax_reduction.working_age.in_effect
            & (share > 0)
        )
        if split.any():
            _, reduction = uc_reductions(benunit, period, parameters, apply_grace=False)
            counted = where(
                split,
                counted_with_and_without_cap(
                    elements,
                    counted,
                    award,
                    benunit("universal_credit_pre_benefit_cap", period),
                    reduction,
                    share,
                ),
                counted,
            )
        by_period = uc_reductions_by_period(
            benunit, period, parameters, apply_grace=False
        )
        if by_period is not None:
            known, awards, _, cap_reductions = by_period
            # A supplied payment can differ from the award after the cap. It
            # belongs to the periods that have an award.
            average = awards - (1 - share) * cap_reductions
            payments = spread_over_awards(benunit, period, award, average)
            monthly = monthly_elements(benunit, period, parameters)
            relevant = min_(monthly, payments)
            # The payment of each period in proportion to its average award.
            relevant = where(
                split,
                counted_with_and_without_cap(
                    monthly, relevant, payments, awards, cap_reductions, share
                ),
                relevant,
            )
            counted = where(
                known & (payments.sum(axis=0) > 0),
                period_total(benunit, period, relevant),
                counted,
            )
        has_universal_credit = benunit(
            "council_tax_reduction_working_age_has_universal_credit", period
        )
        return where(has_universal_credit & has_child_element, counted, 0)
