from policyengine_uk.model_api import *


class housing_benefit_reported_capital(Variable):
    value_type = float
    entity = BenUnit
    label = "Reported Housing Benefit capital"
    documentation = (
        "Whole countable capital of the claimant and partner, including land, "
        "property and ISAs, after valuation, secured debts and disregards. "
        "Zero counts as an entry. A negative value (default -1) leaves the "
        "usual assessment in place. Enter this total for each relevant year. "
        "It replaces only this family's assessment before the Savings Credit "
        "and passport rules. It does not change anyone else's share. "
        "Use housing_benefit_reported_capital when the household calculation "
        "assumes sale expenses on shares sold for free or an ordinary early "
        "Lifetime ISA charge despite terminal illness. Those assumptions "
        "allow for dealing costs and the usual statutory charge. Either can "
        "overpay another family by £6,139.20 a year in the worked examples "
        "unless that family enters its own total here."
    )
    definition_period = YEAR
    unit = GBP
    quantity_type = STOCK
    default_value = -1
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/44",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/44",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/41",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/42",
    )

    def formula(benunit, period, parameters):
        return -1
