from policyengine_uk.model_api import *


class has_qualifying_site_or_mooring_liability(Variable):
    value_type = bool
    entity = BenUnit
    label = "Liable for qualifying site or mooring payments"
    documentation = (
        "Whether this family has an actual or prescribed deemed liability "
        "for qualifying mooring charges for a houseboat, or site payments "
        "for a caravan or mobile home, occupied as its home. Supply this "
        "payment-type and liability fact after establishing that the payment "
        "qualifies under the housing-payment rules outside the model. "
        "It does not establish "
        "overall benefit eligibility: programme-specific age, claim and "
        "accommodation conditions still apply. Enter the qualifying amount "
        "in benunit_rent; benunit_is_rent_liable remains a separate liability "
        "condition. It counts only where the household doesn't rent its home "
        "(tenure_type): a renter's payment for the site is part of the rent. "
        "An owner need not be a tenant or the household head: a supplied "
        "is_liable_for_household_rent of false does not remove the payment, "
        "and the family's non-dependants count as they do for a renter. In "
        "an owned home, a family without this fact does not owe the payment "
        "unless the inputs record it as liable for the household's rent. Put "
        "the household's whole bill in rent. If the benunit_rent amounts of "
        "the families that owe it add up to more than rent, they report one "
        "bill more than once, and the model divides that bill by the number "
        "of people liable, for Housing Benefit and Universal Credit alike. If "
        "the amounts fit within rent, or rent is left out, each family keeps "
        "its own amount. If benunit_rent is left out for every family, each "
        "family's amount is its people's part of rent. A family with this "
        "fact whose benunit_rent is zero gets no support, but it is still "
        "liable, so its adults are not non-dependants of the family that pays. "
        "For Housing Benefit, the owners share a non-dependant deduction in "
        "the proportions of their amounts. "
        "A family that also pays the householder as a boarder or lodger needs "
        "benunit_rent, with both payments in it: without it, the model takes "
        "the payment to the householder as all that the family owes. "
        "If you supply benunit_is_rent_liable for one family, supply it for "
        "every family in the simulation: a family left out reads as false, "
        "which counts as declared not liable and can remove its Housing "
        "Benefit and its Universal Credit housing costs element. "
        "For Universal Credit, independently supply "
        "qualifying_site_or_mooring_provider_is_social to identify a "
        "social provider for this amount; ownership does not identify "
        "the provider. This input covers site and mooring payments only, not "
        "ordinary mortgage payments or other owner costs. It does not "
        "make the family tenants."
    )
    definition_period = YEAR
    default_value = False
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/12",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/12",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/13",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/13",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/1/paragraph/2",
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/1/paragraph/2",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/25",
        "https://www.legislation.gov.uk/nisr/2016/216/regulation/26",
    )
