from policyengine_uk.model_api import *


class income_tax_reductions(Variable):
    value_type = float
    entity = Person
    label = "Income Tax reductions"
    documentation = (
        "The sum of the modelled Step 6 reductions, floored at zero and capped at "
        "Step 5 tax. Individual reduction formulas can limit how much remains "
        "available after earlier reductions. Step 7 charges remain payable. Section "
        "29(4A) further caps certain investment reductions at Step 5 tax less the tax "
        "treated as deducted from Gift Aid. The model holds these investment "
        "reductions together with other reliefs in other_tax_credits and does not "
        "calculate their individual limits."
    )
    definition_period = YEAR
    unit = GBP
    reference = [
        dict(
            title="Income Tax Act 2007 s. 23 (Step 6)",
            href="https://www.legislation.gov.uk/ukpga/2007/3/section/23",
        ),
        dict(
            title="Income Tax Act 2007 s. 29",
            href="https://www.legislation.gov.uk/ukpga/2007/3/section/29",
        ),
    ]

    def formula(person, period, parameters):
        income_tax = parameters(period).gov.hmrc.income_tax
        reductions = max_(0, add(person, period, income_tax.step_6_tax_reductions))
        step_5_tax = max_(0, person("income_tax_pre_charges", period))
        return min_(reductions, step_5_tax)
