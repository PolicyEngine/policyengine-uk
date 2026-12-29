from policyengine_uk.model_api import *
from policyengine_uk.utils.statutory_payments import two_phase_pay, require_earnings


class firm_smp_paid(Variable):
    value_type = float
    entity = Firm
    label = "Firm statutory maternity pay paid"
    documentation = (
        "Statutory maternity pay the firm pays in the year. Supply it as an input where the "
        "amount paid is known. Otherwise it is "
        "firm_smp_weeks_at_earnings_related_rate at the earnings-related rate (family.earnings_rate) of "
        "firm_smp_normal_weekly_earnings, with no cap, plus "
        "firm_smp_weeks_at_prescribed_rate at the lower of the prescribed "
        "rate and the earnings-related rate of those earnings. The weeks count only weeks for "
        "which the payment was due: the continuous employment and lower "
        "earnings limit tests are the user's, not the model's. The lower-of "
        "test is applied to the group's average earnings: it is exact when "
        "everyone in the group is on the same side of the break (£215.91 a "
        "week in 2026-27) and, in a year in which the prescribed rate changes "
        "part-way, the earnings-related rate is not between the two rates "
        "(£187.18 and £194.32 in 2025-26). "
        "Otherwise it overstates pay. "
        "The 39-week limit, the daily rate and rounding up to a penny are in "
        "the inputs, not the formula. The prescribed rate is day-weighted "
        "over the fiscal year from the date the maternity pay rate "
        "changes. "
        "Negative weeks count as 0; weeks above 0 need earnings above 0, or "
        "the formula raises an error. The rules are Great "
        "Britain's."
    )
    definition_period = YEAR
    unit = GBP
    reference = [
        dict(
            title="Social Security Contributions and Benefits Act 1992 s.166",
            href="https://www.legislation.gov.uk/ukpga/1992/4/section/166",
        ),
        dict(
            title="The Statutory Maternity Pay (General) Regulations 1986 (SI 1986/1960) reg 6",
            href="https://www.legislation.gov.uk/uksi/1986/1960/regulation/6",
        ),
    ]

    def formula(firm, period, parameters):
        family = parameters(period).gov.hmrc.statutory_payments.family
        earnings = firm("firm_smp_normal_weekly_earnings", period)
        weeks = {
            name: firm(name, period)
            for name in (
                "firm_smp_weeks_at_earnings_related_rate",
                "firm_smp_weeks_at_prescribed_rate",
            )
        }
        for name, value in weeks.items():
            require_earnings(value, earnings, name, "firm_smp_normal_weekly_earnings")
        return two_phase_pay(family, family.prescribed_rate, *weeks.values(), earnings)
