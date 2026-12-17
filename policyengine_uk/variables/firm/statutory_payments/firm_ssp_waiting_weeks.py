from policyengine_uk.model_api import *


class firm_ssp_waiting_weeks(Variable):
    value_type = float
    entity = Firm
    label = "Firm employee-weeks of sickness unpaid under the statutory sick pay waiting days"
    documentation = (
        "The part of firm_ssp_weeks that the rules before 6 April 2026 did "
        "not pay: the first three qualifying days of each period of "
        "entitlement not linked to an earlier one, and all days of spells "
        "shorter than four days. Used only while "
        "gov.hmrc.statutory_payments.ssp.waiting_days_apply is true. Capped "
        "at firm_ssp_weeks. Negative values count as 0. Defaults to 0. In "
        "2020-21 and 2021-22 the three waiting days did not apply to a "
        "period of incapacity related to coronavirus (SI 2020/374 reg 2, for "
        "periods beginning on or before 24 March 2022, SI 2022/381 reg 2). "
        "Leave those days out. Spells shorter than four days stayed unpaid "
        "and stay in."
    )
    definition_period = YEAR
    hidden_input = True
    unit = "week"
    reference = [
        dict(
            title="Social Security Contributions and Benefits Act 1992 s.155, as at 5 April 2026",
            href="https://www.legislation.gov.uk/ukpga/1992/4/section/155/2026-04-05",
        ),
        dict(
            title="The Statutory Sick Pay (Coronavirus) (Suspension of Waiting Days and General Amendment) Regulations 2020 (SI 2020/374) reg 2",
            href="https://www.legislation.gov.uk/uksi/2020/374/regulation/2/made",
        ),
        dict(
            title="The Statutory Sick Pay (Coronavirus) (Suspension of Waiting Days) (Saving Provision) Regulations 2022 (SI 2022/381) reg 2",
            href="https://www.legislation.gov.uk/uksi/2022/381/made",
        ),
    ]
