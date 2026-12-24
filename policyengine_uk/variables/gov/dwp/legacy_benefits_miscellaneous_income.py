from policyengine_uk.model_api import *
from policyengine_uk.utils.capital_valuation import exact_amount
from policyengine_uk.utils.part_2_capital import part_2_capital_income_components


class legacy_benefits_miscellaneous_income(Variable):
    value_type = float
    entity = Person
    label = "Miscellaneous income outside Part 2 capital for legacy benefits"
    definition_period = YEAR
    unit = GBP
    documentation = (
        "Income Support, Housing Benefit, Pension Credit and the general "
        "Council Tax Reduction calculation count miscellaneous income as "
        "income other than earnings. A loss counts as nil. The trading "
        "allowance is tax relief, so it does not reduce gross receipts. "
        "Income matched to Part 2 capital follows its own rules separately. "
        "At working age the rules generally count gross income unless a "
        "disregard applies. At pension age the rules list the kinds that "
        "count. The survey combines royalties and overseas pensions with "
        "odd jobs, spare-time pay and other receipts. This variable counts them "
        "all, whatever the inputs for its parts say "
        "(uc_unearned_miscellaneous_income), which is a modelling "
        "assumption. The law "
        "does not require every receipt in this category to count. "
        "The model gives royalties no earnings disregard, even when the "
        "first copyright owner qualifies for one at pension age. "
        "At working age it leaves out annuity payments marked here as "
        "Part 2 income even though the law counts them."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/1987/1967/regulation/40",
        "https://www.legislation.gov.uk/uksi/1987/1967/regulation/41",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/40",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/41",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/38",
        "https://www.legislation.gov.uk/ukpga/2002/16/section/15",
        "https://www.legislation.gov.uk/ukpga/2002/16/section/16",
        "https://www.legislation.gov.uk/uksi/2002/1792/regulation/15",
        "https://www.legislation.gov.uk/uksi/2002/1792/regulation/17",
        "https://www.legislation.gov.uk/uksi/2002/1792/schedule/VI/paragraph/5",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/29",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/33",
        "https://www.legislation.gov.uk/uksi/2012/2885/schedule/1/paragraph/16",
        "https://www.legislation.gov.uk/uksi/2012/2885/schedule/1/paragraph/17",
        "https://www.legislation.gov.uk/uksi/2012/2886/schedule/paragraph/54",
        "https://www.legislation.gov.uk/uksi/2012/2886/schedule/paragraph/55",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/1/paragraph/10",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/1/paragraph/11",
        "https://www.legislation.gov.uk/ssi/2012/319/regulation/27",
        "https://www.legislation.gov.uk/ssi/2012/319/regulation/31",
    )

    def formula(person, period, parameters):
        gross = person("miscellaneous_income_before_trading_allowance", period)
        matched, _, _ = part_2_capital_income_components(person, period)
        # Recover each operand's pennies first. A float32 difference can fall
        # a fraction of a penny to either side of an award's threshold.
        marked = exact_amount(matched.get("miscellaneous_income", 0))
        return max_(0, exact_amount(gross) - marked)
