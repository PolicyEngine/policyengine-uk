from policyengine_uk.model_api import *
from policyengine_uk.utils.statutory_payments import lower_rate_pay, require_earnings


class firm_spbp_paid(Variable):
    value_type = float
    entity = Firm
    label = "Firm statutory parental bereavement pay paid"
    documentation = (
        "Statutory parental bereavement pay the firm pays in the year. Supply it as an input where the "
        "amount paid is known. Otherwise it is firm_spbp_weeks times the lower "
        "of the prescribed rate and the earnings-related rate (family.earnings_rate) of firm_spbp_normal_weekly_earnings. It is 0 before the payment started in Great Britain on 6 April 2020. In Northern Ireland it started for children who die on or after 6 April 2022, so leave earlier Northern Ireland weeks out. "
        "The weeks count only weeks for which the payment was due: the "
        "continuous employment and lower earnings limit tests are the "
        "user's, not the model's. The lower-of test is applied to the "
        "group's average earnings: it is exact when everyone in the group "
        "is on the same side of the break (£215.91 a week in 2026-27), "
        "and overstates pay where earnings straddle it. The limits on "
        "weeks, the daily rate and rounding up to a penny are in the "
        "inputs, not the formula. The prescribed rate "
        "(family.prescribed_rate_other) is day-weighted over the fiscal year. "
        "Negative weeks count as 0; where the payment is in force, weeks above "
        "0 need earnings above 0, or the formula raises an error. The rules "
        "are Great Britain's."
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
