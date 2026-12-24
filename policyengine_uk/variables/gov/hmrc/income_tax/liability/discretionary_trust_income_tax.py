from policyengine_uk.model_api import *
from policyengine_uk.utils.income_tax import calc_main_income_tax


class discretionary_trust_income_tax(Variable):
    value_type = float
    entity = Person
    label = "Income tax on income from discretionary trusts"
    documentation = (
        "The part of earned_income_tax that falls on "
        "discretionary_trust_income, taken as the top slice of the person's "
        "non-savings income other than property income. The means tests that "
        "disregard the payments leave this tax out of the tax they take off "
        "other income, with any tax the payments cause on rent from letting "
        "part of the home (legacy_means_test_tax_split). The tax lost with any Personal Allowance the income "
        "tapers away stays with the other income."
    )
    definition_period = YEAR
    unit = GBP
    reference = [
        dict(
            title="Income Tax Act 2007 s. 10",
            href="https://www.legislation.gov.uk/ukpga/2007/3/section/10",
        ),
        dict(
            title="Housing Benefit Regulations 2006 Sch. 5 para. 1 (tax on income that is taken into account)",
            href="https://www.legislation.gov.uk/uksi/2006/213/schedule/5/paragraph/1",
        ),
    ]

    def formula(person, period, parameters):
        trust_income = person("discretionary_trust_income", period)
        if not trust_income.any():
            return person.empty_array()
        rates = parameters(period).gov.hmrc.income_tax.rates
        taxable = person("earned_taxable_income", period)
        gift = person("gift_aid_grossed_up", period)

        def tax(income):
            return calc_main_income_tax(person, period, rates, income, gift)

        return max_(0, tax(taxable) - tax(max_(0, taxable - trust_income)))
