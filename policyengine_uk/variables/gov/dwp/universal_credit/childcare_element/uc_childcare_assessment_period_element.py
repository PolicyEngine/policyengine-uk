from policyengine_uk.model_api import *


class uc_childcare_assessment_period_element(Variable):
    value_type = float
    entity = BenUnit
    label = "Universal Credit childcare element for an assessment period"
    definition_period = MONTH
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/34",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/36",
        "https://www.legislation.gov.uk/nisr/2016/216/regulation/35",
        "https://www.legislation.gov.uk/nisr/2016/216/regulation/38",
    )

    def formula(benunit, period, parameters):
        year = period.offset(-3).this_year
        expenses = benunit.members(
            "uc_childcare_assessment_period_eligible_expenses", period
        )
        relevant_charges = benunit.sum(expenses)
        children = clip(benunit.sum(expenses > 0), 1, 2).astype(int)
        start_days = clip(
            benunit("uc_childcare_assessment_period_start_day", period),
            1,
            period.stop.day,
        )
        amount = benunit.filled_array(0, dtype=float)
        for start_day in np.unique(start_days):
            start = period.start.offset(int(start_day) - 1, "day")
            p = parameters(start).gov.dwp.universal_credit.elements.childcare
            amount = where(
                start_days == start_day,
                min_(p.cap[children], relevant_charges * p.coverage_rate),
                amount,
            )
        return where(benunit("uc_childcare_element_claimed", year), amount, 0)
