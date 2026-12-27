from policyengine_uk.model_api import *

BANDS = ("fixed_sum_under_1000", "fixed_sum_1000_to_10000", "fixed_sum_10000_and_over")


class firm_late_payment_fixed_sums_received(Variable):
    value_type = float
    entity = Firm
    label = "Late payment fixed sums the firm received (memo)"
    documentation = (
        "A memo, in no total: fixed sums for recovery costs customers paid "
        "the firm in the year on business debts they paid late (Late "
        "Payment of Commercial Debts (Interest) Act 1998 s.5A). Formula: "
        "for each debt band, firm_late_payment_fixed_sums_received_<band> "
        "times the band's amount in gov.fees.late_commercial_payment (£40, "
        "£70 or £100)."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/1998/20/section/5A"

    def formula(firm, period, parameters):
        fees = parameters(period).gov.fees.late_commercial_payment
        total = 0
        for band in BANDS:
            count = max_(firm(f"firm_late_payment_{band}_debts_received", period), 0)
            row = getattr(fees, band)
            total = total + count * row.amount * row.in_force
        return total
