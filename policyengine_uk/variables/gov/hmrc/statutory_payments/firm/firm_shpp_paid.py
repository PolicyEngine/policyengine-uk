from policyengine_uk.model_api import *
from policyengine_uk.utils.statutory_payments import lower_rate_pay, require_earnings


class firm_shpp_paid(Variable):
    value_type = float
    entity = Firm
    label = "Firm statutory shared parental pay paid"
    documentation = (
        "Statutory shared parental pay the firm pays in the year. Supply it as an input where the "
        "amount paid is known. Otherwise it is firm_shpp_weeks times the lower "
        "of the prescribed rate and the earnings-related rate (family.earnings_rate) of firm_shpp_normal_weekly_earnings. "
        "The weeks count only weeks for which the payment was due: the "
        "continuous employment and lower earnings limit tests are the "
        "user's, not the model's. The lower-of test is applied to the "
        "group's average earnings: it is exact when everyone in the group "
        "is on the same side of the break (£215.91 a week in 2026-27) and, "
        "in a year in which the prescribed rate changes part-way, the "
        "earnings-related rate is not between the two rates. Otherwise it "
        "overstates pay. The limits on "
        "weeks, the daily rate and rounding up to a penny are in the "
        "inputs, not the formula. The prescribed rate "
        "(family.prescribed_rate_other) is day-weighted over the fiscal year. "
        "Negative weeks count as 0; weeks above 0 need earnings above 0, or "
        "the formula raises an error. The rules are Great Britain's."
    )
    definition_period = YEAR
    unit = GBP
    reference = [
        dict(
            title="Social Security Contributions and Benefits Act 1992 s.171ZY",
            href="https://www.legislation.gov.uk/ukpga/1992/4/section/171ZY",
        ),
        dict(
            title="The Statutory Shared Parental Pay (General) Regulations 2014 (SI 2014/3051) reg 40",
            href="https://www.legislation.gov.uk/uksi/2014/3051/regulation/40",
        ),
    ]

    def formula(firm, period, parameters):
        family = parameters(period).gov.hmrc.statutory_payments.family
        weeks = firm("firm_shpp_weeks", period)
        earnings = firm("firm_shpp_normal_weekly_earnings", period)
        require_earnings(
            weeks,
            earnings,
            "firm_shpp_weeks",
            "firm_shpp_normal_weekly_earnings",
        )
        pay = lower_rate_pay(
            family,
            family.prescribed_rate_other,
            weeks,
            earnings,
        )
        return pay
