from policyengine_uk.model_api import *


class ScottishFamilyPremiumProtection(Enum):
    NONE = "No continuing entitlement"
    STANDARD = "Continuing entitlement at the standard rate"
    HIGHER_LONE_PARENT = "Continuing entitlement at the higher lone-parent rate"


class council_tax_reduction_scottish_family_premium_protection(Variable):
    value_type = Enum
    possible_values = ScottishFamilyPremiumProtection
    default_value = ScottishFamilyPremiumProtection.NONE
    entity = BenUnit
    definition_period = YEAR
    label = "Scottish Council Tax Reduction family premium protection"
    documentation = (
        "The applicant's continuing entitlement established from their award "
        "history. SSI 2016/81 reg. 2 requires entitlement on 30 April 2016 and "
        "continuing family eligibility. An application to reassess an existing "
        "award preserves entitlement. Supply no protection once family "
        "eligibility ceases or the applicant makes a new application. From April "
        "2022 the working-age scheme also requires protected entitlement on "
        "31 March 2022, and a deemed application under regulation 97 preserves "
        "protection. Supply the higher rate for a working-age award if the "
        "applicable saving protects the £22.20 rate. For a pension-age award "
        "supply the standard rate."
    )
    reference = (
        "https://www.legislation.gov.uk/ssi/2016/81/regulation/2/made",
        "https://www.legislation.gov.uk/ssi/2020/25/regulation/5/made",
        "https://www.legislation.gov.uk/ssi/2021/249/regulation/98",
        "https://www.legislation.gov.uk/ssi/2012/319/regulation/20",
    )
