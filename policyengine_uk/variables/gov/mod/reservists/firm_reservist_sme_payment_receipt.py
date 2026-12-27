from policyengine_uk.model_api import *


class firm_reservist_sme_payment_receipt(Variable):
    value_type = float
    entity = Firm
    label = "Reservist SME payments received"
    documentation = (
        "The £500 a month payment the firm received in the year for "
        "mobilised reservist employees from the Ministry of Defence (UK, "
        "from 1 October 2014): firm_reservist_mobilised_fte_months times "
        "£500, if firm_turnover is at most £25.9m, firm_employees is at "
        "most 250 and the firm is not a public body; otherwise 0. A firm "
        "with no turnover or employees entered passes both limits. "
        "Approximations: the law tests turnover in the 12 months before "
        "call-out and the model uses the year's turnover; the law counts "
        "employees and partners and the model counts employees; the law "
        "excludes public authorities listed under the Freedom of "
        "Information Acts, and firm_is_public_body stands for that test. "
        "The limits apply to the employer alone, not its group. Cost awards "
        "are firm_reservist_cost_award_receipt. Exchequer support: a term "
        "of firm_exchequer_support_received. It is not netted off any tax."
    )
    definition_period = YEAR
    unit = GBP
    reference = [
        "https://www.legislation.gov.uk/uksi/2014/2410/regulation/3",
        "https://www.legislation.gov.uk/uksi/2014/2410/schedule/1",
    ]

    def formula(firm, period, parameters):
        p = parameters(period).gov.mod.reservists
        months = max_(firm("firm_reservist_mobilised_fte_months", period), 0)
        eligible = (
            (firm("firm_turnover", period) <= p.sme_turnover_limit)
            & (firm("firm_employees", period) <= p.sme_employee_limit)
            & ~firm("firm_is_public_body", period)
        )
        return where(eligible, months * p.sme_payment_per_month, 0)
