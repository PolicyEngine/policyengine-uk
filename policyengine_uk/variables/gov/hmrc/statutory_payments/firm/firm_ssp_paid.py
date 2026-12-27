from policyengine_uk.model_api import *
from policyengine_uk.utils.statutory_payments import require_earnings


class firm_ssp_paid(Variable):
    value_type = float
    entity = Firm
    label = "Firm statutory sick pay paid"
    documentation = (
        "Statutory sick pay the firm pays in the year, from the facts of the "
        "absences, so the same inputs give the cost under the rules before "
        "and after 6 April 2026. Supply it as an input where the amount paid "
        "is known. Otherwise it is firm_ssp_weeks times the weekly amount, "
        "less the share of those weeks in firm_ssp_waiting_weeks while "
        "waiting days apply, plus, once the lower earnings limit test no "
        "longer applies, firm_ssp_weeks_below_lower_earnings_limit at their "
        "own weekly amount. The weekly amount is the weekly rate, or from 6 "
        "April 2026 the lower of the weekly rate and 80% of the group's "
        "average normal weekly earnings. The lower-of test is applied to "
        "that average: it is exact when everyone in the group is on the same "
        "side of the break (£154.06 a week in 2026-27), and overstates pay "
        "where earnings straddle it. From 6 April 2026 the formula raises an "
        "error where weeks are supplied without "
        "earnings above 0. The "
        "waiting share of the main group is applied to the group below the "
        "lower earnings limit too; that matters only in a reform that keeps "
        "waiting days but drops the earnings test. The 28-week limit, the "
        "linking of spells, the daily rate and rounding up to a penny are in "
        "the inputs, not the formula. The transitional rules of SI 2026/373 "
        "regs 3 to 6 are not modelled. Negative weeks count as 0. "
        "No statutory sick pay has been recoverable from HMRC since 6 April "
        "2014 "
        "(SI 2014/897), apart from the coronavirus rebate of 2020 to 2022, "
        "which is not modelled. The rules are Great Britain's."
    )
    definition_period = YEAR
    unit = GBP
    reference = [
        dict(
            title="Social Security Contributions and Benefits Act 1992 ss.151 to 157",
            href="https://www.legislation.gov.uk/ukpga/1992/4/part/11",
        ),
        dict(
            title="Social Security Contributions and Benefits Act 1992 Sch 11",
            href="https://www.legislation.gov.uk/ukpga/1992/4/schedule/11",
        ),
        dict(
            title="Employment Rights Act 2025 ss.10 and 11",
            href="https://www.legislation.gov.uk/ukpga/2025/36/part/1/crossheading/statutory-sick-pay",
        ),
        dict(
            title="The Employment Rights Act 2025 (Commencement No. 3 and Transitional Provisions) Regulations 2026 (SI 2026/373)",
            href="https://www.legislation.gov.uk/uksi/2026/373/made",
        ),
    ]

    def formula(firm, period, parameters):
        p = parameters(period).gov.hmrc.statutory_payments.ssp
        weeks = max_(firm("firm_ssp_weeks", period), 0)
        waiting = min_(max_(firm("firm_ssp_waiting_weeks", period), 0), weeks)
        low_weeks = max_(firm("firm_ssp_weeks_below_lower_earnings_limit", period), 0)
        earnings = max_(firm("firm_ssp_normal_weekly_earnings", period), 0)
        low_earnings = max_(
            firm(
                "firm_ssp_normal_weekly_earnings_below_lower_earnings_limit",
                period,
            ),
            0,
        )
        # From 6 April 2026 the pay is capped at a share of earnings, so
        # weeks without earnings would give nothing.
        require_earnings(
            weeks,
            earnings,
            "firm_ssp_weeks",
            "firm_ssp_normal_weekly_earnings",
            applies=p.earnings_cap.applies,
        )
        require_earnings(
            low_weeks,
            low_earnings,
            "firm_ssp_weeks_below_lower_earnings_limit",
            "firm_ssp_normal_weekly_earnings_below_lower_earnings_limit",
            applies=bool(p.earnings_cap.applies)
            and not bool(p.lower_earnings_limit_applies),
        )
        has_weeks = weeks > 0
        payable_share = where(
            p.waiting_days_apply & has_weeks,
            (weeks - waiting) / where(has_weeks, weeks, 1),
            1,
        )
        rate = where(
            p.earnings_cap.applies,
            min_(p.weekly_rate, p.earnings_cap.rate * earnings),
            p.weekly_rate,
        )
        low_rate = where(
            p.earnings_cap.applies,
            min_(p.weekly_rate, p.earnings_cap.rate * low_earnings),
            p.weekly_rate,
        )
        low_paid = where(p.lower_earnings_limit_applies, 0, low_weeks * low_rate)
        return payable_share * (weeks * rate + low_paid)
