from policyengine_uk.model_api import *


class discretionary_trust_payments(Variable):
    value_type = float
    entity = Person
    label = "payments from discretionary or accumulation trusts, after the trust's tax"
    documentation = (
        "Annual income payments that UK resident trustees chose to make to the "
        "person in the year. A negative entry counts as nil "
        "(discretionary_trust_payments_received). Enter the amount paid, not the amount before tax: the "
        '"actual amount" on the trustees\' statement. The model adds the tax the '
        "person is treated as having paid (discretionary_trust_tax_credit), at "
        "the trust rate, to get the income that income tax charges "
        "(discretionary_trust_income). This income is not part of "
        "miscellaneous_income, so don't enter it there as well. "
        "Income tax charges it as non-savings income, so the starting rate for "
        "savings and the savings and dividend allowances don't apply. Universal "
        "Credit counts the amount paid. So does Council Tax Reduction for "
        "working-age people in Scotland (for everyone from April 2022, and "
        "before then for people with Universal Credit) and in Oxford (for "
        "people with Universal Credit). The means tests for the older benefits, "
        "for Pension Credit and for the other Council Tax Reduction schemes "
        "disregard it. At pension age the law disregards only part of a payment "
        "for food, ordinary clothing or footwear, household fuel, rent, council "
        "tax, water charges or other housing costs: usually £20 a week, but £10 "
        "where £10 of certain war or widows' benefits is disregarded too, and in "
        "Housing Benefit and Council Tax Reduction £5 or nothing where £15 of "
        "Widowed Parent's Allowance is. This input does not say what a payment "
        "was for, so the model disregards all of it. "
        "Leave out four kinds of payment. First, income the person has a right "
        "to as it arises (an interest in possession trust), which keeps its "
        "character: enter the person's share, before the trustees' tax, as "
        "interest (other_investment_income), dividends (dividend_income) or "
        "rent (property_income). Second, payments from trustees who are not UK "
        "resident, which carry no tax credit: enter them in "
        "miscellaneous_income and miscellaneous_income_from_trusts. Third, "
        "payments from a trust whose income is taxed on its settlor, or on a "
        "parent of the child who is paid (ITTOIA 2005 ss. 619, 629 and 685A). "
        "Fourth, payments of capital, and payments from a trust that holds "
        "personal injury compensation."
    )
    definition_period = YEAR
    unit = GBP
    reference = [
        dict(
            title="Income Tax Act 2007 s. 493",
            href="https://www.legislation.gov.uk/ukpga/2007/3/section/493",
        ),
        dict(
            title="Income Tax Act 2007 s. 494",
            href="https://www.legislation.gov.uk/ukpga/2007/3/section/494",
        ),
        dict(
            title="Universal Credit Regulations 2013 reg. 66(1)(j)",
            href="https://www.legislation.gov.uk/uksi/2013/376/regulation/66",
        ),
        dict(
            title="DWP Decision makers' guide ch. 28, para. 28502 (income paid at the discretion of trustees is a voluntary payment)",
            href="https://assets.publishing.service.gov.uk/media/69a16975f534e7e99adaea96/dmg-ch-28.pdf",
        ),
        dict(
            title="State Pension Credit Regulations 2002 Sch. IV para. 11",
            href="https://www.legislation.gov.uk/uksi/2002/1792/schedule/IV/paragraph/11",
        ),
    ]
    uprating = "gov.economic_assumptions.indices.obr.per_capita.gdp"
