from policyengine_uk.model_api import *


class firm_basic_loss_payment_received(Variable):
    value_type = float
    entity = Firm
    label = "Basic loss payments the firm received (memo)"
    documentation = (
        "A memo, in no total: basic loss payments the firm received in the "
        "year when its interests in land were compulsorily acquired (Land "
        "Compensation Act 1973 s.33A). Formula: for each set of figures, "
        "the value of interests worth up to £1,000,000 times the rate, plus "
        "the number of larger interests times the cap, reading the rows of "
        "gov.fees.loss_payments. Compensation for a taking of property, not "
        "support or public service income."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/1973/26/section/33A"

    def formula(firm, period, parameters):
        p = parameters(period).gov.fees.loss_payments
        total = 0
        for k, key in (("england", "basic_england"), ("earlier", "basic_earlier")):
            row, cap = getattr(p, key), getattr(p, key + "_cap")
            value = max_(
                firm(f"firm_basic_loss_interest_value_received_{k}", period), 0
            )
            count = max_(
                firm(f"firm_basic_loss_large_interests_received_{k}", period), 0
            )
            total = (
                total
                + row.in_force * value * row.rate
                + cap.in_force * count * cap.amount
            )
        return total
