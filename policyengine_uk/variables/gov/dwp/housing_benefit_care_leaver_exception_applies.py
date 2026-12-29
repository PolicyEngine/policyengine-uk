from policyengine_uk.model_api import *


class housing_benefit_care_leaver_exception_applies(Variable):
    value_type = bool
    entity = BenUnit
    label = "Claimant or partner is a care leaver under Housing Benefit's age limit"
    documentation = (
        "Whether the claimant or their partner is a care leaver "
        "(is_housing_benefit_care_leaver) under the age limit: 25, or 22 before "
        "31 May 2021. Both of Housing Benefit's routes to the shared "
        "accommodation rate read it: a single claimant is then not a young "
        "individual (is_housing_benefit_young_individual), and a family without "
        "exclusive use of self-contained accommodation keeps the one-bedroom "
        "rate (housing_benefit_LHA_category). The regulations for people over "
        "State Pension Credit's qualifying age kept the limit at 22. They "
        "except a claimant whose partner is a care leaver."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/2",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/13D",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/13D",
        "https://www.legislation.gov.uk/uksi/2021/546/made",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/2",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/14D",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/14D",
        "https://www.legislation.gov.uk/nisr/2021/118/made",
    )

    def formula(benunit, period, parameters):
        p = parameters(period).gov.dwp.LHA.care_leaver_exception
        person = benunit.members
        # HB Regs 2006 reg 13D(2)(a)(ii): "neither the claimant nor his partner
        # ... is a person ... to whom the circumstances in any of paragraphs (b)
        # to (f) or (i) of the definition of young individual applies (certain
        # care leavers)". Each of those paragraphs has the age limit. The
        # pension-age regulations define "care leaver" with their own limit
        # (SI 2006/214 reg 13D(12)).
        # The two limits were the same until 2021, so only later years need to
        # know which regulations apply (before 2015 the model can't tell).
        age_limit = p.housing_benefit_age_limit
        pension_age_limit = p.housing_benefit_pension_age_regulations_age_limit
        if pension_age_limit != age_limit:
            age_limit = benunit.project(
                where(
                    benunit("housing_benefit_pension_age_regulations_apply", period),
                    pension_age_limit,
                    age_limit,
                )
            )
        return benunit.any(
            person("is_claimant_or_partner", period)
            & person("is_housing_benefit_care_leaver", period)
            & (person("age", period) < age_limit)
        )
