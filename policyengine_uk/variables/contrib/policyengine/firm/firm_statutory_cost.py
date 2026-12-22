from policyengine_uk.model_api import *


class firm_statutory_cost(Variable):
    label = "Firm statutory costs that are not taxes"
    documentation = (
        "Costs the law puts on the firm that are not taxes: the extra pay "
        "needed to meet the minimum wage, the automatic enrolment employer "
        "minimum contribution, statutory sick and family pay less what the "
        "firm recovers, protective awards for failing to consult on "
        "collective redundancies, and packaging extended producer "
        "responsibility disposal and administration fees, statutory "
        "redundancy pay, guarantee pay, medical and maternity suspension "
        "pay, paid time off to look for work in a redundancy, and the "
        "shortfall against the agricultural minimum wages of Scotland, "
        "Wales and Northern Ireland. It is kept out of firm_tax, "
        "firm_only_tax, firm_borne_tax, firm_tax_change_total and "
        "firm_tax_incidence, and is not a term of gov_tax. The terms are not "
        "on the same footing with the paybill: firm_minimum_wage_cost is "
        "extra pay on top of firm_paybill, while statutory pay is part of "
        "firm_paybill, so firm_statutory_payments_net_cost is the part of "
        "that pay the firm cannot recover, not an addition to it. Guarantee "
        "pay, suspension pay and time-off pay are also part of the paybill, "
        "paid for time the firm gets no work; redundancy pay is not "
        "earnings and the agricultural wage shortfall is pay on top of it. "
        "Do not add "
        "firm_statutory_cost to the paybill. firm_protective_award_cost "
        "arises only where the firm failed to consult: it is an award for a "
        "breach, not a cost of complying. The ONS classes the packaging "
        "disposal fee as a tax on products; the regulations call it a fee, "
        "and it is kept here by design. There is no corporation tax "
        "feedback: supplied profits are already net of these costs. To add "
        "a statutory cost, add its variable to the list."
    )
    entity = Firm
    definition_period = YEAR
    value_type = float
    unit = GBP
    adds = [
        "firm_minimum_wage_cost",
        "firm_auto_enrolment_employer_contribution",
        "firm_statutory_payments_net_cost",
        "firm_protective_award_cost",
        "firm_packaging_epr_fee",
        "firm_statutory_redundancy_pay",
        "firm_guarantee_pay",
        "firm_suspension_pay",
        "firm_redundancy_time_off_pay",
        "firm_agricultural_wage_cost",
    ]
