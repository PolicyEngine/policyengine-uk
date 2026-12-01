from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.universal_credit.childcare_element._assessment_periods import (
    assessment_periods_with_childcare_inputs,
)


class uc_childcare_element_eligible_children(Variable):
    value_type = int
    entity = BenUnit
    label = "Universal Credit childcare element eligible children"
    documentation = (
        "Number of distinct children or qualifying young persons with "
        "eligible childcare charges in the model year. For annual family "
        "charges, add the recorded number of children covered solely by "
        "those charges. If the allocation is unknown, family-only charges "
        "use all eligible children and mixed charges use the count with "
        "individually attributed charges."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/36",
        "https://www.legislation.gov.uk/nisr/2016/216/regulation/38",
    )

    def formula(benunit, period, parameters):
        person = benunit.members
        eligible = person("is_eligible_for_uc_childcare_costs", period)
        has_charges = person("childcare_expenses", period) > 0
        with_charges = benunit.sum(eligible & has_charges)
        family_charges = benunit.any(person("is_uc_claimant", period) & has_charges)
        eligible_count = benunit.sum(eligible)
        additional_children = benunit(
            "uc_childcare_additional_children_with_family_charges", period
        )
        estimated_count = where(with_charges == 0, eligible_count, with_charges)
        annual_count = where(
            family_charges,
            where(
                additional_children >= 0,
                min_(eligible_count, with_charges + additional_children),
                estimated_count,
            ),
            with_charges,
        )

        dated_input = person.filled_array(False, dtype=bool)
        dated_charges = person.filled_array(False, dtype=bool)
        for month in assessment_periods_with_childcare_inputs(benunit, period):
            dated_input |= person("uc_childcare_assessment_period_expenses", month) >= 0
            dated_charges |= (
                person("uc_childcare_assessment_period_eligible_expenses", month) > 0
            )
        return where(benunit.any(dated_input), benunit.sum(dated_charges), annual_count)
