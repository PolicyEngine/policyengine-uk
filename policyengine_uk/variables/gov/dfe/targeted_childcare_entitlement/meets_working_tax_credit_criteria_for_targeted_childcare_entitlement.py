from policyengine_uk.model_api import *
from policyengine_uk.utils.supplied_inputs import supplied_input


class meets_working_tax_credit_criteria_for_targeted_childcare_entitlement(Variable):
    value_type = bool
    entity = BenUnit
    label = "meets Working Tax Credit criteria for targeted childcare entitlement"
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2014/2147/regulation/1/2024-04-01",
        "https://www.legislation.gov.uk/ukpga/2002/21/section/7",
        "https://www.gov.uk/hmrc-internal-manuals/tax-credits-technical-manual/tctm07042",
    )

    def formula(benunit, period, parameters):
        gov = parameters(period).gov
        p = gov.dfe.targeted_childcare_entitlement
        working_tax_credit = benunit("working_tax_credit", period) > 0
        # The childcare test uses the award’s income basis. Current income
        # substitutes when the simulation has no preceding-year income input.
        income = benunit("tax_credits_current_year_income", period)
        previous_income = supplied_input(
            benunit, "tax_credits_current_year_income", period.last_year
        )
        if previous_income is not None:
            means_test = gov.dwp.tax_credits.means_test
            income = min_(
                max_(previous_income, income - means_test.income_rise_disregard),
                income + means_test.income_fall_disregard,
            )

        return working_tax_credit & (income <= p.income_limit.tax_credits)
