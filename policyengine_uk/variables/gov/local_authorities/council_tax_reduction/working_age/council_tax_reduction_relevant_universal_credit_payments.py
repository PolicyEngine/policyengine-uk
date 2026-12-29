from policyengine_uk.model_api import *
from policyengine_uk.utils.benefit_cap import uc_grace_period_share
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.config import (
    is_scotland_scheme,
)
from policyengine_uk.variables.gov.dwp.universal_credit._assessment_periods import (
    spread_over_awards,
)
from policyengine_uk.variables.gov.dwp.universal_credit.deductions._reduction_allocation import (
    uc_reductions_by_period,
)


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
        "limited capability elements are never income. For a family with "
        "student income, which can end the award in some assessment periods "
        "only, the elements are compared with the award in each period."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/ssi/2021/249/regulation/57"

    def formula(benunit, period, parameters):
        child_element = benunit("uc_child_element", period)
        disabled_child_additions = add(
            benunit,
            period,
            [
                "uc_individual_disabled_child_element",
                "uc_individual_severely_disabled_child_element",
            ],
        )
        childcare_element = benunit("uc_childcare_element", period)
        award = benunit(
            "council_tax_reduction_working_age_universal_credit_award", period
        )
        has_child_element = child_element > 0
        elements = child_element + disabled_child_additions + childcare_element
        counted = min_(elements, award)
        by_period = uc_reductions_by_period(
            benunit, period, parameters, apply_grace=False
        )
        if by_period is not None:
            known, awards, _, cap_reductions = by_period
            # A supplied payment can differ from the award after the cap. It
            # belongs to the periods that have an award.
            grace = uc_grace_period_share(benunit, period, parameters)
            average = awards - (1 - grace) * cap_reductions
            payments = spread_over_awards(award, average)
            monthly = elements / MONTHS_IN_YEAR
            relevant = min_(monthly, payments)
            scotland = parameters(period).gov.local_authorities.scotland
            split = (
                is_scotland_scheme(benunit.household("country", period))
                & scotland.council_tax_reduction.working_age.in_effect
                & (grace > 0)
            )
            # Reg 57(2)(d): only a limit between the two awards changes
            # the result. Scale both parts to the same supplied annual total.
            year = average.sum(axis=0)
            divisor = where(year > 0, year, 1)
            capped = award * (awards - cap_reductions) / divisor
            uncapped = award * awards / divisor
            relevant = where(
                split & (capped < monthly) & (monthly < uncapped),
                (1 - grace) * capped + grace * monthly,
                relevant,
            )
            counted = where(
                known & (payments.sum(axis=0) > 0),
                relevant.sum(axis=0),
                counted,
            )
        has_universal_credit = benunit(
            "council_tax_reduction_working_age_has_universal_credit", period
        )
        return where(has_universal_credit & has_child_element, counted, 0)
