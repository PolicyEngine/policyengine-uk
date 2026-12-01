from policyengine_uk.model_api import *


class equitable_life_payment_capital(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    unit = GBP
    quantity_type = STOCK
    label = "Capital retained from Equitable Life payments"
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/2980/made",
        "https://www.legislation.gov.uk/ukpga/2004/10/section/6",
        "https://www.legislation.gov.uk/uksi/2012/2885/schedule/6/paragraph/29A",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/5/paragraph/33",
        "https://www.legislation.gov.uk/ssi/2012/319/regulation/41",
    )
    documentation = (
        "Capital a person retains from payments under SI 2013/2980 regs 2 "
        "and 3. Keep it out of the ordinary capital inputs and "
        "part_2_capital_value. Pensioner Council Tax Reduction counts it "
        "as Part 2 capital in Wales (Sch 5 para 33) and as ordinary "
        "capital on Scotland's general route (reg 41 and Sch 4). Scotland "
        "uses the Pension Credit assessment on Savings Credit only. England "
        "disregards the payment under Sch 6 para 29A, Part 1. The model "
        "applies the disregard of entitlement under Age-Related Payments "
        "Act 2004 s.6 and SI 2013/2980 reg 5 to retained cash for Great "
        "Britain Housing Benefit and Pension Credit. Northern Ireland "
        "Housing Benefit (SR 2006/406 Sch 7 para 31A, Part II) falls outside "
        "this routing. This input defaults to nil."
    )
