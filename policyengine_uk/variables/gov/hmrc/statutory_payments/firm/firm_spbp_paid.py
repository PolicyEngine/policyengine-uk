from policyengine_uk.model_api import *
from policyengine_uk.utils.statutory_payments import lower_rate_pay, require_earnings


class firm_spbp_paid(Variable):
    value_type = float
    entity = Firm
    label = "Firm statutory parental bereavement pay paid"
    documentation = (
        "Statutory parental bereavement pay the firm pays in the year. Supply it as an input where the "
        "amount paid is known. Otherwise it is firm_spbp_weeks times the lower "
        "of the prescribed rate and the earnings-related rate (family.earnings_rate) of firm_spbp_normal_weekly_earnings. It is 0 before the payment started on 6 April 2020. "
        "The weeks count only weeks for which the payment was due: the "
        "continuous employment and lower earnings limit tests are the "
        "user's, not the model's. The lower-of test is applied to the "
        "group's average earnings: it is exact when everyone in the group "
        "is on the same side of the break (£215.91 a week in 2026-27), "
        "and overstates pay where earnings straddle it. The limits on "
        "weeks, the daily rate and rounding up to a penny are in the "
        "inputs, not the formula. The prescribed rate "
        "(family.prescribed_rate_other) is day-weighted over the fiscal year. "
        "Negative weeks count as 0; weeks above 0 need earnings above 0, or "
        "the formula raises an error. The rules are Great Britain's. "
        "Northern Ireland's parental bereavement pay has had the "
        "same rate in every year from 2022-23. From 6 April 2026 it is also "
        "paid for a miscarriage before 24 weeks (SR 2026/63), and needs no "
        "26 weeks of service (SR 2026/74): a Northern Ireland firm counts "
        "those weeks in firm_spbp_weeks; a Great Britain firm does not. Not "
        "checked or gated for Northern Ireland: the firm's recovery of this "
        "pay, which firm_statutory_payments_net_cost nets off, and the "
        "start date (6 April 2022 in Northern Ireland; the model's switch "
        "is on from 6 April 2020)."
    )
    definition_period = YEAR
    unit = GBP
    reference = [
        dict(
            title="Social Security Contributions and Benefits Act 1992 s.171ZZ9",
            href="https://www.legislation.gov.uk/ukpga/1992/4/section/171ZZ9",
        ),
        dict(
            title="The Statutory Parental Bereavement Pay (General) Regulations 2020 (SI 2020/233) reg 20",
            href="https://www.legislation.gov.uk/uksi/2020/233/regulation/20",
        ),
        dict(
            title="Statutory Rule 2026/63 (Northern Ireland): parental bereavement leave and pay for miscarriage",
            href="https://www.legislation.gov.uk/nisr/2026/63/made",
        ),
        dict(
            title="Statutory Rule 2026/74 (Northern Ireland): parental bereavement pay from day one",
            href="https://www.legislation.gov.uk/nisr/2026/74/made",
        ),
    ]

    def formula(firm, period, parameters):
        family = parameters(period).gov.hmrc.statutory_payments.family
        weeks = firm("firm_spbp_weeks", period)
        earnings = firm("firm_spbp_normal_weekly_earnings", period)
        require_earnings(
            weeks,
            earnings,
            "firm_spbp_weeks",
            "firm_spbp_normal_weekly_earnings",
            applies=family.in_force.spbp,
        )
        pay = lower_rate_pay(
            family,
            family.prescribed_rate_other,
            weeks,
            earnings,
        )
        return pay * family.in_force.spbp
