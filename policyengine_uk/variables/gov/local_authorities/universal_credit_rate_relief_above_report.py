from policyengine_uk.model_api import *
from policyengine_uk.utils.supplied_inputs import _supplied_value


def reported_rates_support(household, period):
    # Floor each family before summing so a negative report cannot offset
    # another family’s support in a shared home.
    person = household.members
    # Before 2015 calculating Council Tax Benefit requires unavailable
    # pension and ESA parameters. NI uses the report unless supplied.
    if period.start.year < 2015:
        family = household.simulation.populations["benunit"]
        award = _supplied_value(family, "council_tax_benefit", period)
        if award is None:
            award = family("council_tax_benefit_reported", period) - family(
                "domestic_rates_support_removed", period
            )
        return household.sum(
            family.project(max_(award, 0)) * (family.members_position == 0)
        )
    return household.sum(
        max_(person.benunit("council_tax_benefit", period), 0)
        * person("is_benunit_head", period)
    )


class universal_credit_rate_relief_above_report(Variable):
    value_type = float
    entity = BenUnit
    label = "Rate Relief with Universal Credit above the family's report"
    documentation = (
        "The part of a family's Rate Relief (universal_credit_rate_relief) "
        "above the Council Tax Reduction it reports. A Northern Ireland "
        "report may be this same relief (policyengine-uk#2681), and "
        "household_benefits already counts it."
    )
    definition_period = YEAR
    unit = GBP

    def formula_2017_01_01(benunit, period, parameters):
        return max_(
            benunit("universal_credit_rate_relief", period)
            - max_(benunit("council_tax_benefit", period), 0)
            - benunit("domestic_rates_support_removed", period),
            0,
        )
