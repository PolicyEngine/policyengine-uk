from policyengine_uk.model_api import *


class discretionary_trust_payments(Variable):
    value_type = float
    entity = Person
    label = "payments from discretionary or accumulation trusts, after the trust's tax"
    documentation = (
        "Income payments that UK resident trustees chose to make to the person "
        "in the year. Enter the amount paid, not the amount before tax: the "
        '"actual amount" on the trustees\' statement. The model adds the tax the '
        "person is treated as having paid (discretionary_trust_tax_credit), at "
        "the trust rate, to get the income that income tax charges "
        "(discretionary_trust_income). This income is not part of "
        "miscellaneous_income, so don't enter it there as well. "
        "Income tax charges it as non-savings income, so the starting rate for "
        "savings and the savings and dividend allowances don't apply. Universal "
        "Credit, and Scotland's Council Tax Reduction for working-age people, "
        "count the amount paid. The means tests for the older benefits, for "
        "Pension Credit and for the other Council Tax Reduction schemes "
        "disregard it. At pension age the law counts payments for food, "
        "clothing, fuel, rent, council tax or other housing costs above £20 a "
        "week, which this input does not identify. "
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
