from policyengine_uk.model_api import *


class firm_statutory_redundancy_pay(Variable):
    value_type = float
    entity = Firm
    label = "Firm statutory redundancy pay"
    documentation = (
        "Statutory redundancy payments the firm owes employees it makes "
        "redundant in the year (ERA 1996 ss.135 and 162; Employment Rights "
        "(Northern Ireland) Order 1996 Art. 197). Each year of service earns "
        "half a week's pay below age 22, one week from 22 to 40 and one and a "
        "half weeks from 41, so the cost is the sum over the three age bands "
        "of years times weeks per year, times a week's pay capped at the "
        "limit. The limit is gov.economy_ni.employment_rights.redundancy."
        "week_pay_limit where firm_region is Northern Ireland, and "
        "gov.dbt.employment_rights.redundancy.week_pay_limit (ERA 1996 "
        "s.227(1)) elsewhere, including an unknown region. The cap is applied "
        "here, to firm_redundancy_weekly_pay, which stays uncapped because "
        "firm_redundancy_time_off_pay reads it too. The inputs must already "
        "exclude employees with less than 2 years' service and count at most "
        "20 years for each employee. Redundancy pay is a payment on top of "
        "firm_paybill, not wages (s.27(2)(d)). It is separate from "
        "firm_termination_awards, which only drives Class 1A National "
        "Insurance; the model does not pass one into the other. Limits are "
        "confirmed from 6 April 2022, so years before then give 0. Negative "
        "inputs count as 0."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/1996/18/section/135",
        "https://www.legislation.gov.uk/ukpga/1996/18/section/162",
        "https://www.legislation.gov.uk/ukpga/1996/18/section/227",
        "https://www.legislation.gov.uk/nisi/1996/1919/article/197",
        "https://www.legislation.gov.uk/nisi/1996/1919/article/23",
    )

    def formula(firm, period, parameters):
        gov = parameters(period).gov
        gb = gov.dbt.employment_rights.redundancy
        ni = gov.economy_ni.employment_rights.redundancy
        weeks = gb.weeks_per_year
        region = firm("firm_region", period)
        in_ni = region == region.possible_values.NORTHERN_IRELAND
        limit = where(in_ni, ni.week_pay_limit, gb.week_pay_limit)
        in_effect = where(in_ni, ni.in_effect, gb.in_effect)
        weekly_pay = min_(max_(firm("firm_redundancy_weekly_pay", period), 0), limit)
        weeks_of_pay = (
            max_(firm("firm_redundancy_service_years_under_22", period), 0)
            * weeks.under_22
            + max_(firm("firm_redundancy_service_years_22_to_40", period), 0)
            * weeks.from_22_to_40
            + max_(firm("firm_redundancy_service_years_41_and_over", period), 0)
            * weeks.from_41
        )
        return in_effect * weeks_of_pay * weekly_pay
