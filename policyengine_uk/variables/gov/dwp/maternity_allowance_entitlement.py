from policyengine_uk.model_api import *


class maternity_allowance_entitlement(Variable):
    label = "Annual Maternity Allowance entitlement"
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/1992/4/section/35A"
    documentation = "Maternity Allowance for the supplied weeks, using the standard rate after the April uprating. For mixed work, supply assessed average earnings."

    def formula_2015(person, period, parameters):
        april = f"{period.start.year}-04-30"
        allowance = parameters(april).gov.dwp.maternity_allowance
        standard_rate = allowance.standard_weekly_rate
        threshold = allowance.earnings_threshold
        earnings = person("maternity_allowance_average_weekly_earnings", period)
        work_weeks = person("maternity_allowance_employment_weeks", period)
        class_2_weeks = person("maternity_allowance_class_2_weeks", period)
        class_2_rate = person("maternity_allowance_class_2_average_weekly_rate", period)
        assisting_weeks = person("maternity_allowance_assisting_weeks", period)
        leave = max_(person("maternity_allowance_leave_weeks", period), 0)

        # Each contribution week carries the standard rate in force that week.
        class_2_rate = where(class_2_rate >= 0, class_2_rate, standard_rate)
        covered_weeks = min_(max_(class_2_weeks, 0), 13)
        deemed_earnings = (
            covered_weeks * class_2_rate / 0.9 + (13 - covered_weeks) * threshold
        ) / 13
        assessable_earnings = where(
            (earnings < 0) & (class_2_weeks >= 0), deemed_earnings, earnings
        )

        full_class_2_cover = class_2_weeks >= 13
        eligible = (work_weeks >= 26) & (
            (assessable_earnings >= threshold) | full_class_2_cover
        )
        weekly_entitlement = where(
            full_class_2_cover,
            standard_rate,
            min_(0.9 * assessable_earnings, standard_rate),
        )
        return where(
            eligible,
            weekly_entitlement * min_(leave, 39),
            where(assisting_weeks >= 26, 0.9 * threshold * min_(leave, 14), 0),
        )
