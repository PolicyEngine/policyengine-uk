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
        "It is also 0 before 2022-23 for a firm whose firm_region is Northern "
        "Ireland, where the payment covers children who die on or after 6 "
        "April 2022 (family.in_force.spbp_northern_ireland), unless "
        "firm_family_pay_employees_work_in_great_britain is set. "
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
            title="Social Security Contributions and Benefits Act 1992 s.171ZZ9",
            href="https://www.legislation.gov.uk/ukpga/1992/4/section/171ZZ9",
        ),
        dict(
            title="The Statutory Parental Bereavement Pay (General) Regulations 2020 (SI 2020/233) reg 20",
            href="https://www.legislation.gov.uk/uksi/2020/233/regulation/20",
        ),
        dict(
            title="The Statutory Parental Bereavement Pay (General) (No. 2) Regulations (Northern Ireland) 2023 (SR 2023/155) reg 2",
            href="https://www.legislation.gov.uk/nisr/2023/155/regulation/2",
        ),
    ]

    def formula(firm, period, parameters):
        family = parameters(period).gov.hmrc.statutory_payments.family
        region = firm("firm_region", period)
        available = (
            (region != region.possible_values.NORTHERN_IRELAND)
            | family.in_force.spbp_northern_ireland
            | firm("firm_family_pay_employees_work_in_great_britain", period)
        )
        applies = family.in_force.spbp & available
        weeks = firm("firm_spbp_weeks", period)
        earnings = firm("firm_spbp_normal_weekly_earnings", period)
        require_earnings(
            weeks,
            earnings,
            "firm_spbp_weeks",
            "firm_spbp_normal_weekly_earnings",
            applies=applies,
        )
        pay = lower_rate_pay(
            family,
            family.prescribed_rate_other,
            weeks,
            earnings,
        )
        return pay * applies
