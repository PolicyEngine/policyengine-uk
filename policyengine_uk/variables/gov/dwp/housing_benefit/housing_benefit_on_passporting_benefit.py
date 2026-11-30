from policyengine_uk.model_api import *


class housing_benefit_on_passporting_benefit(Variable):
    label = "On a benefit that passports the Housing Benefit means test"
    documentation = (
        "Whether a benefit passports the family's Housing Benefit income and "
        "capital tests. The model reads positive Income Support, income-based "
        "Jobseeker's Allowance or income-related Employment and Support "
        "Allowance on a claimant's or partner's award. It reads positive "
        "annual Universal Credit entitlement before the benefit cap and "
        "deductions at any claimant or partner age. The Universal Credit limb "
        "applies from 28 October 2013 in Great Britain and 8 May 2018 in "
        "Northern Ireland."
    )
    entity = BenUnit
    definition_period = YEAR
    value_type = bool
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/2",
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/4/paragraph/12",
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/5/paragraph/4",
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/6/paragraph/5",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/2",
        "https://www.legislation.gov.uk/nisr/2006/405/schedule/5/paragraph/12",
        "https://www.legislation.gov.uk/nisr/2006/405/schedule/6/paragraph/4",
        "https://www.legislation.gov.uk/nisr/2006/405/schedule/7/paragraph/5",
    )

    def formula(benunit, period, parameters):
        p = parameters(
            period
        ).gov.dwp.housing_benefit.means_test.universal_credit_passport
        country = benunit.household("country", period)
        # Great Britain's date applies everywhere but Northern Ireland,
        # including an unknown country.
        universal_credit_limb = where(
            country == country.possible_values.NORTHERN_IRELAND,
            p.northern_ireland,
            p.great_britain,
        )
        # Read Universal Credit before the benefit cap and deductions:
        # entitlement counts whether or not DWP pays it.
        on_universal_credit = benunit("is_uc_entitled", period) & universal_credit_limb
        on_legacy_benefit = benunit(
            "in_receipt_of_income_support_jsa_ib_or_esa_ir", period
        )
        return on_universal_credit | on_legacy_benefit
