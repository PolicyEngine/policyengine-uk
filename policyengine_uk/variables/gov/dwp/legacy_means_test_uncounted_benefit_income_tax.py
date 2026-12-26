from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.pension_credit.pension_credit_earnings_income_tax import (
    PRE_CHARGE_TAX,
    supplement_tax_change,
)


class legacy_means_test_uncounted_benefit_income_tax(Variable):
    value_type = float
    entity = Person
    label = "Income tax added by benefits the legacy means tests do not count"
    documentation = (
        "The income tax before the winter fuel payment charge that Carer's "
        "Allowance Supplement and the Scottish Carer Supplement add to the "
        "person's tax. They are taxed, but the legacy means tests leave them "
        "out. The amount can fall on either partner, and be negative for one "
        "of them, through Marriage Allowance. The tests also work out tax "
        "with pay taken out, and there these benefits can seem to add more, "
        "for example by using up the starting rate for savings. This amount "
        "is the most that the tests leave out."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2003/1/section/660",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/33",
        "https://www.legislation.gov.uk/uksi/2002/1792/regulation/17",
    )

    def formula(person, period, parameters):
        return supplement_tax_change(person, period, PRE_CHARGE_TAX)
