from policyengine_uk.model_api import *
from policyengine_uk.utils.single_precision import exact_amount


class carried_interest_profits(Variable):
    value_type = float
    entity = Person
    label = "Carried interest taxed as the profits of a trade"
    documentation = (
        "From 2026-27 an individual who receives carried interest is treated "
        "as carrying on a trade, whose profits are 72.5% of qualifying "
        "carried interest (ITTOIA 2005 s. 23I(2)). They are charged to "
        "Income Tax and Class 4 National Insurance, and the carried interest "
        "(capital_gains_carried_interest) is no longer a chargeable gain. "
        "The model treats all of it as qualifying, UK-taxed and without "
        "permitted deductions: non-qualifying carried interest, which counts "
        "in full, was already taxed as income and is not in that input. "
        "It is not counted as relevant UK earnings for pension relief, or as "
        "earnings in means tests. Nil before 2026-27."
    )
    definition_period = YEAR
    unit = GBP
    reference = [
        dict(
            title="Income Tax (Trading and Other Income) Act 2005 s. 23I",
            href="https://www.legislation.gov.uk/ukpga/2005/5/section/23I",
        ),
        dict(
            title="Finance Act 2026 s. 58",
            href="https://www.legislation.gov.uk/ukpga/2026/11/section/58",
        ),
    ]

    def formula(person, period, parameters):
        share = parameters(period).gov.hmrc.income_tax.carried_interest.taxable_share
        # The share of the pennies entered, so that a total that comes to a limit
        # exactly doesn't end a fraction of a penny above it. Above £131,072 two
        # amounts a penny apart can be stored as one, and then this can't tell.
        return share * exact_amount(person("carried_interest_taxed_as_income", period))
