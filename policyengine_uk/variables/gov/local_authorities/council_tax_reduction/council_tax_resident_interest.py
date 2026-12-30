from policyengine_uk.model_api import *


class CouncilTaxResidentInterest(Enum):
    UNKNOWN = "Resident interest not established"
    FREEHOLDER = "Resident freeholder"
    NON_INFERIOR_LEASEHOLDER = "Resident with a non-inferior leasehold interest"
    STATUTORY_SECURE_OR_INTRODUCTORY_TENANT = (
        "Resident statutory, secure or introductory tenant"
    )
    CONTRACTUAL_LICENSEE = "Resident contractual licensee"
    RESIDENT_ONLY = "Other resident"


class council_tax_resident_interest(Variable):
    value_type = Enum
    possible_values = CouncilTaxResidentInterest
    default_value = CouncilTaxResidentInterest.UNKNOWN
    entity = Person
    label = "Resident's council tax property-interest class"
    definition_period = YEAR
    set_input = set_input_dispatch_by_period
    documentation = (
        "The first paragraph of LGFA 1992 section 6(2)(a)-(e) that applies "
        "to this resident. Record a leaseholder here only after verifying "
        "that their interest is not inferior to another resident's interest. "
        "This is a property-interest fact, not CTR eligibility. Household "
        "tenure alone does not establish each person's interest. UNKNOWN "
        "is the default. In England, the model uses the verified hierarchy "
        "only when every adult resident's class is known; otherwise it keeps "
        "its existing household-head, partner and rent-sharing inference. In a "
        "shared Newham home that inference leaves out a resident whose entered "
        "class ranks below another resident's. "
        "Household members are treated as residents, and non-resident-owner "
        "liability is not identified. Facts apply throughout the model year; "
        "earlier supplied facts carry forward, so update them when they "
        "change. No daily transition is apportioned. Other countries retain "
        "their existing liability calculation."
    )
    reference = "https://www.legislation.gov.uk/ukpga/1992/14/section/6"
