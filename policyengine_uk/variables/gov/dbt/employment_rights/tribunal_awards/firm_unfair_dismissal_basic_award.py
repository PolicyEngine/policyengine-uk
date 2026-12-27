from policyengine_uk.model_api import *


class firm_unfair_dismissal_basic_award(Variable):
    value_type = float
    entity = Firm
    label = "Basic awards for unfair dismissal the firm paid"
    documentation = (
        "Basic awards the firm paid in the year to employees it dismissed "
        "unfairly (ERA 1996 ss.119 and 120; Northern Ireland ER(NI)O 1996 "
        "arts 153 and 154). Formula: years of service by age band "
        "(firm_unfair_dismissal_service_years_<band>) times 0.5, 1 or 1.5 "
        "weeks' pay, times firm_unfair_dismissal_weekly_pay capped at the "
        "week's pay limit for the firm's region "
        "(gov.dbt.employment_rights.redundancy.week_pay_limit or the Northern "
        "Ireland one); plus firm_unfair_dismissals_protected_reason times "
        "the minimum basic award. In Northern Ireland, "
        "firm_unfair_dismissal_ni_procedure_floor_shortfall_weeks times the "
        "same capped week's pay is added: the four-week floor for a "
        "dismissal made without the statutory procedure (art 154(1A)). It "
        "is an input because the floor works employee by employee. Great "
        "Britain has no such floor. The model caps one average week's pay for "
        "the firm, not each employee's, and assumes the minimum binds for "
        "protected-reason dismissals. Not modelled: reductions for conduct "
        "or for a redundancy payment already made. Paid to the employee, a "
        "term of firm_penalties_and_awards. The week's pay limit is coded from "
        "2022-23, so earlier years give 0 (not modelled)."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/1996/18/section/119",
        "https://www.legislation.gov.uk/nisi/1996/1919/article/153",
        "https://www.legislation.gov.uk/nisi/1996/1919/article/154",
    )

    def formula(firm, period, parameters):
        gov = parameters(period).gov
        p = gov.dbt.employment_rights.unfair_dismissal.basic_award
        gb = gov.dbt.employment_rights.redundancy
        ni = gov.economy_ni.employment_rights
        region = firm("firm_region", period)
        in_ni = region == region.possible_values.NORTHERN_IRELAND
        limit = where(in_ni, ni.redundancy.week_pay_limit, gb.week_pay_limit)
        # The limit is coded from 2022-23; earlier years give 0 (not modelled).
        limit = limit * where(in_ni, ni.redundancy.in_effect, gb.in_effect)
        weekly_pay = min_(
            max_(firm("firm_unfair_dismissal_weekly_pay", period), 0), limit
        )
        weeks = p.weeks_per_year
        weeks_of_pay = (
            max_(firm("firm_unfair_dismissal_service_years_under_22", period), 0)
            * weeks.under_22
            + max_(firm("firm_unfair_dismissal_service_years_22_to_40", period), 0)
            * weeks.from_22_to_40
            + max_(firm("firm_unfair_dismissal_service_years_41_and_over", period), 0)
            * weeks.from_41
        )
        minimum = where(
            in_ni,
            ni.unfair_dismissal.minimum_protected_reason,
            p.minimum_protected_reason,
        )
        protected = max_(firm("firm_unfair_dismissals_protected_reason", period), 0)
        # Northern Ireland's four-week floor, ER(NI)O 1996 art 154(1A).
        shortfall = max_(
            firm("firm_unfair_dismissal_ni_procedure_floor_shortfall_weeks", period),
            0,
        )
        floor_weeks = where(in_ni, shortfall, 0)
        return (weeks_of_pay + floor_weeks) * weekly_pay + protected * minimum
