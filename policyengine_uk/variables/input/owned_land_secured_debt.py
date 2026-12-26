from policyengine_uk.model_api import *


class owned_land_secured_debt(Variable):
    value_type = float
    entity = Household
    label = "Debt secured on owned land"
    documentation = (
        "Outstanding encumbrances secured specifically on the household's "
        "land-only plots. Excludes main-home mortgage debt and unsecured debt. "
        "Deducted after the 10% for sale expenses in the capital valuation of "
        "the legacy means tests (HB, IS, JSA, ESA and Pension Credit) and "
        "the Council Tax Reduction household route, flooring land at nil. "
        "The omission of standalone land from Universal Credit is a model "
        "limitation. Regulation 46 generally counts capital unless disregarded. "
        "The value and the debt are household "
        "totals across the class, so debt on one asset offsets equity in "
        "another. The survey lacks reliable property-specific "
        "debt flags, so the default zero is a modelling approximation unless "
        "supplied explicitly."
    )
    definition_period = YEAR
    unit = GBP
    quantity_type = STOCK
    default_value = 0
    uprating = "gov.economic_assumptions.indices.obr.per_capita.gdp"
    reference = (
        "https://www.legislation.gov.uk/uksi/2002/1792/regulation/19",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/47",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/45",
        "https://www.legislation.gov.uk/uksi/1987/1967/regulation/49",
        "https://www.legislation.gov.uk/uksi/1996/207/regulation/111",
        "https://www.legislation.gov.uk/uksi/2008/794/regulation/113",
        "https://www.legislation.gov.uk/uksi/2012/2885/schedule/1/paragraph/32",
        "https://www.legislation.gov.uk/uksi/2012/2886/schedule/paragraph/65",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/1/paragraph/26",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/6/paragraph/28",
        "https://www.legislation.gov.uk/ssi/2012/319/regulation/42",
        "https://www.legislation.gov.uk/ssi/2012/303/regulation/46",
        "https://www.legislation.gov.uk/ssi/2021/249/regulation/70",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/46",
    )
