from policyengine_uk.model_api import *

UK_GROUPS = {"basic_rate": 0, "higher_rate": 1, "additional_rate": 2}
SCOTTISH_GROUPS = {
    "scottish_starter_rate": 0,
    "scottish_basic_rate": 1,
    "scottish_intermediate_rate": 2,
    "scottish_higher_rate": 3,
}


def _grossed_up(value, rate):
    # HMRC's method for reg 108(3)(b): the tax on the items, grossed up for
    # the benefit of the employees having no tax to pay on them.
    return max_(value, 0) * rate / (1 - rate)


class firm_paye_settlement_tax(Variable):
    value_type = float
    entity = Firm
    label = "Firm income tax under PAYE settlement agreements"
    documentation = (
        "Income tax the firm pays, as its own liability, on the expenses "
        "payments and benefits in its PAYE settlement agreements (Income Tax "
        "(Pay As You Earn) Regulations 2003 regs 105 to 108). For each group "
        "of employees with the same highest rate of tax, the tax is the value "
        "of the items times the rate, grossed up by 1 / (1 - rate) for the "
        "employees' benefit of having no tax to pay on them (reg 108(3)(b)); "
        "the grossing formula is HMRC's method (PAYE Settlement Agreements "
        "manual PSA1170). Rates are the income tax rates of the model year: "
        "the rest of the UK's for England, Wales (whose rates have kept the "
        "same totals since 2019-20) and Northern Ireland, and Scotland's for "
        "Scottish taxpayers. Before 2024-25 Scotland had no advanced rate, so "
        "items in that group give 0; before 2018-19 it had the rest of the "
        "UK's three bands, so the starter, basic and intermediate groups take "
        "the basic rate. Class 1B on the agreements is "
        "firm_class_1b_ni, whose base takes the tax from firm_psa_income_tax, "
        "not from this variable."
    )
    definition_period = YEAR
    unit = GBP
    reference = [
        dict(
            title="Income Tax (Pay As You Earn) Regulations 2003 reg 108",
            href="https://www.legislation.gov.uk/uksi/2003/2682/regulation/108",
        ),
        dict(
            title="HMRC PAYE Settlement Agreements manual PSA1170",
            href="https://www.gov.uk/hmrc-internal-manuals/paye-settlement-agreements/psa1170",
        ),
    ]

    def formula(firm, period, parameters):
        rates = parameters(period).gov.hmrc.income_tax.rates
        uk = rates.uk.rates
        scotland = rates.scotland.rates.rates
        total = 0
        for group, index in UK_GROUPS.items():
            value = firm(f"firm_psa_settled_value_{group}", period)
            total = total + _grossed_up(value, uk[index])
        # Before 2018-19 Scotland had the rest of the UK's three bands, so the
        # starter, basic and intermediate groups take the first and the higher
        # group the second.
        three_bands = len(scotland) < 5
        for group, index in SCOTTISH_GROUPS.items():
            value = firm(f"firm_psa_settled_value_{group}", period)
            band = int(index == 3) if three_bands else index
            total = total + _grossed_up(value, scotland[band])
        # From 2024-25 Scotland has six bands: the fifth is the advanced rate
        # and the last the top rate. Before, the fifth band was the top rate.
        advanced = firm("firm_psa_settled_value_scottish_advanced_rate", period)
        top = firm("firm_psa_settled_value_scottish_top_rate", period)
        if len(scotland) > 5:
            total = total + _grossed_up(advanced, scotland[4])
        total = total + _grossed_up(top, scotland[-1])
        return total
