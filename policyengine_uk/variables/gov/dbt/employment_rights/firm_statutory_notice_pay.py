from policyengine_uk.model_api import *


class firm_statutory_notice_pay(Variable):
    value_type = float
    entity = Firm
    label = "Firm pay for statutory minimum notice (memo)"
    documentation = (
        "Pay for the statutory minimum notice the firm gives employees it "
        "dismisses: leavers times weeks of notice times a week's pay. A memo: "
        "it is in no total, because pay during notice is part of every "
        "worker's normal pay and so already in firm_paybill. Weeks follow ERA "
        "1996 s.86(1) (Employment Rights (Northern Ireland) Order 1996 "
        "Art. 118(1) is the same): none below one month's continuous "
        "employment, then one week for each complete year of service, at "
        "least gov.dbt.employment_rights.notice.minimum_weeks (one week, which "
        "covers service under two years) and at most maximum_weeks (twelve "
        "weeks from twelve years). The model takes the complete years of one "
        "average service, firm_notice_average_service_years, which is an "
        "approximation when leavers' service differs. A week's pay is not "
        "capped (s.227 does not apply to ss.88 and 89). Not modelled: notice "
        "longer than the minimum under the contract (s.87(4)), the employee's "
        "own notice (s.86(2)), and the set-offs and exclusions in ss.88 to "
        "91. Negative inputs count as 0."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/1996/18/section/86",
        "https://www.legislation.gov.uk/ukpga/1996/18/section/87",
        "https://www.legislation.gov.uk/ukpga/1996/18/section/88",
        "https://www.legislation.gov.uk/nisi/1996/1919/article/118",
    )

    def formula(firm, period, parameters):
        p = parameters(period).gov.dbt.employment_rights.notice
        leavers = max_(firm("firm_notice_leavers", period), 0)
        service = max_(firm("firm_notice_average_service_years", period), 0)
        weekly_pay = max_(firm("firm_notice_weekly_pay", period), 0)
        qualifies = service * MONTHS_IN_YEAR >= p.minimum_service
        weeks = clip(
            np.floor(service) * p.weeks_per_year_of_service,
            p.minimum_weeks,
            p.maximum_weeks,
        )
        return leavers * where(qualifies, weeks, 0) * weekly_pay
