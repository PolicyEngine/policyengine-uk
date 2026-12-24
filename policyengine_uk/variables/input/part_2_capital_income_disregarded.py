from policyengine_uk.model_api import *


class part_2_capital_income_disregarded(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    unit = GBP
    quantity_type = FLOW
    label = "Separate disregard for income from Part 2 capital"
    reference = (
        "https://www.legislation.gov.uk/uksi/2002/1792/schedule/IV",
        "https://www.legislation.gov.uk/uksi/2006/214/schedule/5",
        "https://www.legislation.gov.uk/uksi/2012/2885/schedule/5",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/4",
        "https://www.legislation.gov.uk/ssi/2012/319/schedule/3",
    )
    documentation = (
        "Share of gross part_2_capital_income that Pension Credit disregards "
        "under Sch IV paras 10, 11, 13 and 14 for qualifying home-income-plan "
        "interest, discretionary trustee payments and personal-injury "
        "payments. Enter the annual amount. The input defaults to nil, "
        "and the formula caps it at the matched share of gross receipts. "
        "On the general routes for Great Britain pension-age Housing Benefit "
        "and national pensioner Council Tax Reduction, supply the amounts "
        "under the relevant schedules in "
        "part_2_capital_income_disregarded_for_housing_benefit and "
        "part_2_capital_income_disregarded_for_council_tax_reduction "
        "and set each corresponding _supplied flag to true when the "
        "scheme's amount differs from the Pension Credit amount. "
        "On Savings Credit only, the Pension Credit income assessment already "
        "applies the separate disregard at any Part 2 value. "
        "The schemes can give different amounts, including where someone "
        "also has a war-pension or widowed parent's or mother's allowance "
        "disregard. PC Sch IV para 11(3)(b) gives a £10 weekly trustee "
        "disregard. HB Sch 5 para 12(3)(b)–(c), England Sch 5 para 12(3)(b)–(c) "
        "and Wales Sch 4 para 12(3)(b)–(c) give £10, £5 or nil. Scotland "
        "Sch 3 para 11(3)(b) refers to £10 disregarded under para 1, which "
        "disregards war pensions in full. Para 11(3)(c) refers to £15 "
        "disregarded under para 6 or 7. The April 2025 and April 2026 "
        "texts include para 7, which the November 2026 text omits. "
        "In a synthetic report with a £30 weekly discretionary trustee fuel "
        "payment, £15 weekly reported Widowed Parent’s Allowance and no war "
        "pension, the Pension Credit schedule disregards £520 annually from "
        "the trustee payment and the HB and CTR schedules disregard £260 on "
        "the supplied amounts. Home-income-plan and personal-injury "
        "conditions can also differ."
    )


class part_2_capital_income_disregarded_for_housing_benefit(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    unit = GBP
    quantity_type = FLOW
    default_value = 0
    label = "Separate Part 2 payment disregard for pension-age Housing Benefit"
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/214/schedule/5",
        "https://www.legislation.gov.uk/nisr/2006/406/schedule/6",
    )
    documentation = (
        "Annual payment disregard on the general route (GB Schedule 5 or NI Schedule 6) "
        "above £10,000 of Part 2 capital, capped at matched receipts. Set "
        "part_2_capital_income_disregarded_for_housing_benefit_supplied "
        "to true to use this amount, including zero. Otherwise the Pension "
        "Credit amount applies in Great Britain and zero in Northern Ireland."
    )


class part_2_capital_income_disregarded_for_council_tax_reduction(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    unit = GBP
    quantity_type = FLOW
    default_value = 0
    label = "Separate Part 2 payment disregard for pensioner Council Tax Reduction"
    reference = (
        "https://www.legislation.gov.uk/uksi/2012/2885/schedule/5",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/4",
        "https://www.legislation.gov.uk/ssi/2012/319/schedule/3",
    )
    documentation = (
        "Annual payment disregard under the applicable national schedule on "
        "the pensioner general route above £10,000 of Part 2 capital, capped "
        "at matched receipts. Set "
        "part_2_capital_income_disregarded_for_council_tax_reduction_supplied "
        "to true to use this amount, including zero. Otherwise the Pension "
        "Credit amount applies."
    )


class part_2_capital_income_disregarded_for_housing_benefit_supplied(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    default_value = False
    label = "Separate Part 2 disregard supplied for Housing Benefit"
    documentation = (
        "Use this person's part_2_capital_income_disregarded_for_housing_benefit, "
        "including zero. If false, use part_2_capital_income_disregarded "
        "in Great Britain and zero in Northern Ireland."
    )


class part_2_capital_income_disregarded_for_council_tax_reduction_supplied(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    default_value = False
    label = "Separate Part 2 disregard supplied for Council Tax Reduction"
    documentation = (
        "Use this person's part_2_capital_income_disregarded_for_council_tax_reduction, "
        "including zero. If false, use part_2_capital_income_disregarded."
    )
