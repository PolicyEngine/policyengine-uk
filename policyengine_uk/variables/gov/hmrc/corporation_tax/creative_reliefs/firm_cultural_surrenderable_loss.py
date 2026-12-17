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
        "deduction. This is the loss attributable to the additional "
        "deduction, which cannot be set against other profits or "
        "surrendered as group relief (s.1217MB(3), s.1217SB(3), "
        "s.1218ZDB(3)), so firm_profits_before_patent_box adds it back. "
        "The model takes the whole of it as surrendered for the credit, and "
        "takes the year to be the completion period: before completion "
        "(s.1217MA, s.1217SA, s.1218ZDA) not even the rest of the loss "
        "could be set against other profits. Unused loss brought forward "
        "and earlier deductions and surrenders are left out."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2009/4/section/1217KA",
        "https://www.legislation.gov.uk/ukpga/2009/4/section/1217RH",
        "https://www.legislation.gov.uk/ukpga/2009/4/section/1218ZCI",
        "https://www.legislation.gov.uk/ukpga/2009/4/section/1217MB",
        "https://www.legislation.gov.uk/ukpga/2009/4/section/1217SB",
        "https://www.legislation.gov.uk/ukpga/2009/4/section/1218ZDB",
    )

    def formula(firm, period, parameters):
        deduction = firm("firm_cultural_additional_deduction", period)
        trading = (
            firm("firm_taxable_trading_profit", period)
            - firm("firm_capital_allowances", period)
            - deduction
        )
        loss = max_(-trading, 0)
        return min_(loss, deduction)
