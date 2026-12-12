from policyengine_uk.model_api import *


class firm_cultural_surrenderable_loss(Variable):
    value_type = float
    entity = Firm
    label = "Firm theatre, orchestra or museums surrenderable loss"
    documentation = (
        "Loss surrendered for a theatre, orchestra or museums and galleries "
        "exhibition tax credit: the lower of the trade's loss and the "
        "additional deduction (CTA 2009 s.1217KA, s.1217RH, s.1218ZCI). The "
        "loss is trading profit less capital allowances and the additional "
        "deduction. The model takes the whole loss as surrendered. Model "
        "assumptions, which can only give a smaller credit than the law: the "
        "loss is first reduced by the year's other profits, against which "
        "the model already sets it, and by any loss surrendered as group "
        "relief. Unused loss brought forward and earlier deductions and "
        "surrenders are left out."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2009/4/section/1217KA",
        "https://www.legislation.gov.uk/ukpga/2009/4/section/1217RH",
        "https://www.legislation.gov.uk/ukpga/2009/4/section/1218ZCI",
    )

    def formula(firm, period, parameters):
        deduction = firm("firm_cultural_additional_deduction", period)
        trading = (
            firm("firm_taxable_trading_profit", period)
            - firm("firm_capital_allowances", period)
            - deduction
        )
        loss = max_(-trading, 0)
        other_profits = max_(firm("firm_non_trading_profits", period), 0)
        surrendered = max_(firm("firm_trading_loss_surrendered", period), 0)
        return min_(max_(loss - other_profits - surrendered, 0), deduction)
