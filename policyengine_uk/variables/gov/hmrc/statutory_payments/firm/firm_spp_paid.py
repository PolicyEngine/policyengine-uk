from policyengine_uk.model_api import *
from policyengine_uk.utils.statutory_payments import lower_rate_pay, require_earnings


class firm_spp_paid(Variable):
    value_type = float
    entity = Firm
    label = "Firm statutory paternity pay paid"
    documentation = (
        "Statutory paternity pay the firm pays in the year. Supply it as an input where the "
        "amount paid is known. Otherwise it is firm_spp_weeks times the lower "
        "of the prescribed rate and the earnings-related rate (family.earnings_rate) of firm_spp_normal_weekly_earnings. "
        "The weeks count only weeks for which the payment was due: the "
        "continuous employment and lower earnings limit tests are the "
        "user's, not the model's. The lower-of test is applied to the "
        "group's average earnings: it is exact when everyone in the group "
        "is on the same side of the break (£215.91 a week in 2026-27), "
        "and overstates pay where earnings straddle it. The limits on "
        "weeks, the daily rate and rounding up to a penny are in the "
        "inputs, not the formula. The prescribed rate is day-weighted over "
        "the fiscal year from the date the maternity pay rate changes; in "
        "2026 this payment changed one day later. Negative inputs count as "
        "0. The rules are Great Britain's; years before 2020-21 are not "
        "verified."
    )
    definition_period = YEAR
    unit = GBP
    reference = [
        dict(
            title="Social Security Contributions and Benefits Act 1992 s.171ZE",
            href="https://www.legislation.gov.uk/ukpga/1992/4/section/171ZE",
        ),
        dict(
            title="The Statutory Paternity Pay and Statutory Adoption Pay (Weekly Rates) Regulations 2002 (SI 2002/2818) reg 2",
            href="https://www.legislation.gov.uk/uksi/2002/2818/regulation/2",
        ),
    ]

    def formula(firm, period, parameters):
        family = parameters(period).gov.hmrc.statutory_payments.family
        weeks = firm("firm_spp_weeks", period)
        earnings = firm("firm_spp_normal_weekly_earnings", period)
        require_earnings(
            weeks,
            earnings,
            "firm_spp_weeks",
            "firm_spp_normal_weekly_earnings",
        )
        pay = lower_rate_pay(
            family,
            weeks,
            earnings,
        )
        return pay
