from policyengine_uk.model_api import *
from policyengine_uk.utils.statutory_payments import lower_rate_pay, require_earnings


class firm_sncp_paid(Variable):
    value_type = float
    entity = Firm
    label = "Firm statutory neonatal care pay paid"
    documentation = (
        "Statutory neonatal care pay the firm pays in the year. Supply it as an input where the "
        "amount paid is known. Otherwise it is firm_sncp_weeks times the lower "
        "of the prescribed rate and the earnings-related rate (family.earnings_rate) of firm_sncp_normal_weekly_earnings. It is 0 before the payment started on 6 April 2025. "
        "It is also 0 for a firm whose firm_region is Northern Ireland, where "
        "the payment is not available (family.in_force.sncp_northern_ireland), "
        "unless firm_family_pay_employees_work_in_great_britain is set. "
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
        "Negative weeks count as 0; where the payment is in force, weeks above "
        "0 need earnings above 0, or the formula raises an error. The rules "
        "are Great Britain's."
    )
    definition_period = YEAR
    unit = GBP
    reference = [
        dict(
            title="Social Security Contributions and Benefits Act 1992 s.171ZZ19",
            href="https://www.legislation.gov.uk/ukpga/1992/4/section/171ZZ19",
        ),
        dict(
            title="The Statutory Neonatal Care Pay (General) Regulations 2025 (SI 2025/376) reg 25",
            href="https://www.legislation.gov.uk/uksi/2025/376/regulation/25",
        ),
        dict(
            title="HMRC Statutory Payments Manual SPM167100",
            href="https://www.gov.uk/hmrc-internal-manuals/statutory-payments-manual/spm167100",
        ),
    ]

    def formula(firm, period, parameters):
        family = parameters(period).gov.hmrc.statutory_payments.family
        region = firm("firm_region", period)
        available = (
            (region != region.possible_values.NORTHERN_IRELAND)
            | family.in_force.sncp_northern_ireland
            | firm("firm_family_pay_employees_work_in_great_britain", period)
        )
        applies = family.in_force.sncp & available
        weeks = firm("firm_sncp_weeks", period)
        earnings = firm("firm_sncp_normal_weekly_earnings", period)
        require_earnings(
            weeks,
            earnings,
            "firm_sncp_weeks",
            "firm_sncp_normal_weekly_earnings",
            applies=applies,
        )
        pay = lower_rate_pay(
            family,
            family.prescribed_rate_other,
            weeks,
            earnings,
        )
        return pay * applies
