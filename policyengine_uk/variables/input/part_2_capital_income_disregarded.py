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
        "Great Britain Housing Benefit and pensioner Council Tax Reduction "
        "use the Pension Credit amount when Part 2 capital exceeds £10,000. "
        "The schemes can give different amounts, including where someone "
        "also has a war-pension or widowed parent's or mother's allowance "
        "disregard. PC Sch IV para 11(3)(b) gives a £10 weekly trustee "
        "disregard. HB Sch 5 para 12(3)(b)–(c), England Sch 5 para 12(3)(b)–(c) "
        "and Wales Sch 4 para 12(3)(b)–(c) give £10, £5 or nil. Scotland "
        "Sch 3 para 11(3)(b) refers to £10 disregarded under para 1, which "
        "disregards war pensions in full. Para 11(3)(c) refers to £15 "
        "disregarded under para 6 or 7. The April 2025 and April 2026 "
        "texts include para 7, which the November 2026 text omits. For "
        "example, a £30 weekly trustee fuel payment alongside a £15 "
        "weekly widowed parent's allowance and no war pension gives a "
        "£520 annual trustee disregard in Pension Credit, £260 more "
        "than Housing Benefit and the three pensioner Council Tax "
        "Reduction schedules allow. Home-income-plan and personal-injury "
        "conditions can also differ. The tax deductions can retain tax on "
        "separately disregarded receipts in private pension income in all "
        "three means tests and in miscellaneous income in Pension Credit "
        "and Housing Benefit."
    )
