from policyengine_uk.model_api import *


class firm_redundancy_time_off_pay(Variable):
    value_type = float
    entity = Firm
    label = "Firm pay for time off to look for work in redundancy"
    documentation = (
        "Pay for time off that employees under notice of redundancy take to "
        "look for work or arrange training (ERA 1996 ss.52 and 53), at the "
        "most the law allows: 40% of a week's pay for each employee over the "
        "notice period (s.53(5), gov.dbt.employment_rights.redundancy."
        "time_off_pay_limit). It is employees times that share times "
        "firm_redundancy_weekly_pay, uncapped, because the limit in s.227 "
        "does not apply to s.53. The result is a maximum: the hours actually "
        "taken are not modelled. The pay is wages, inside firm_paybill, for "
        "hours the firm gets no work; do not add it to the paybill. Northern "
        "Ireland's equivalent was not checked, so firms there give 0. "
        "Negative inputs count as 0."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/1996/18/section/52",
        "https://www.legislation.gov.uk/ukpga/1996/18/section/53",
        "https://www.legislation.gov.uk/ukpga/1996/18/section/227",
    )

    def formula(firm, period, parameters):
        p = parameters(period).gov.dbt.employment_rights.redundancy
        region = firm("firm_region", period)
        in_ni = region == region.possible_values.NORTHERN_IRELAND
        employees = max_(firm("firm_redundancy_time_off_employees", period), 0)
        weekly_pay = max_(firm("firm_redundancy_weekly_pay", period), 0)
        return where(in_ni, 0, employees * p.time_off_pay_limit * weekly_pay)
