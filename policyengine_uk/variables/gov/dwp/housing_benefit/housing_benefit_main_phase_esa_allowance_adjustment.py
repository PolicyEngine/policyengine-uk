from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.housing_benefit._esa_components import (
    component_weeks,
    support_component_weeks,
)


class housing_benefit_main_phase_esa_allowance_adjustment(Variable):
    value_type = float
    entity = BenUnit
    label = "Housing Benefit main-phase ESA personal allowance adjustment"
    definition_period = YEAR
    unit = GBP
    documentation = (
        "Replaces the lower age-based working-age adult allowance with its "
        "main-phase ESA amount, using the existing higher allowance parameters. "
        "This is a difference, not an additional personal allowance. Pension-age "
        "allowances and adult premiums are not modified."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/3/paragraph/1",
        "https://www.legislation.gov.uk/nisr/2006/405/schedule/4/part/I",
    )

    def formula(benunit, period, parameters):
        p = parameters(period).gov.dwp.housing_benefit.allowances
        age = benunit("eldest_claimant_or_partner_age", period)
        single = benunit("is_housing_benefit_single_claimant", period)
        lone_parent = benunit("is_housing_benefit_lone_parent", period)
        couple = benunit("is_couple", period)
        # Para 1A requires the claimant personally. A lone award in a
        # couple could be the partner's, so retain the claimant input there.
        weeks = benunit("housing_benefit_has_main_phase_esa", period) * WEEKS_IN_YEAR
        if period.start.year >= 2015:
            # Para 1A(a) asks for the conditions of para 21, as the components
            # do. An entered decision beside an earlier claim can meet them.
            support, work = component_weeks(benunit, period)
            main_phase = max_(
                benunit.max(support + work),
                support_component_weeks(benunit, period, support, work),
            )
            weeks = max_(weeks, ~couple * main_phase)
        weekly_adjustment = (
            single * (age < p.age_threshold.older) * (p.single.older - p.single.younger)
            + lone_parent
            * (age < p.age_threshold.younger)
            * (p.lone_parent.older - p.lone_parent.younger)
            + couple
            * (age < p.age_threshold.younger)
            * (p.couple.older - p.couple.younger)
        )
        # A reform can reduce a higher allowance below the younger amount.
        # Preserve the signed difference rather than silently overriding it.
        return where(
            benunit("housing_benefit_pension_age_regulations_apply", period),
            0,
            weekly_adjustment * weeks,
        )
