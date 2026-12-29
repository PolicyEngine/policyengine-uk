from policyengine_uk.model_api import *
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
        by_period = uc_reductions_by_period(benunit, period, parameters)
        if by_period is not None:
            known, awards, _, cap_reductions = by_period
            # A supplied payment can differ from the award after the cap. It
            # belongs to the periods that have an award.
            awards = spread_over_awards(award, awards - cap_reductions)
            counted = where(
                known & (awards.sum(axis=0) > 0),
                min_(elements / MONTHS_IN_YEAR, awards).sum(axis=0),
                counted,
            )
        has_universal_credit = benunit(
            "council_tax_reduction_working_age_has_universal_credit", period
        )
        return where(has_universal_credit & has_child_element, counted, 0)
