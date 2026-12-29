from policyengine_uk.model_api import *


class is_housing_benefit_care_leaver(Variable):
    value_type = bool
    entity = Person
    label = "Care leaver for Housing Benefit"
    documentation = (
        "Whether this person left care by a route that Housing Benefit lists "
        "(HB Regs 2006 reg 2(1), 'young individual', paragraphs (b) to (f) and "
        "(i); Northern Ireland: SR 2006/405 reg 2(1), paragraphs (b) and (c)). "
        "The main routes are a care order that ended after they turned 16 and, "
        "outside Scotland, having ever been accommodated by a local authority "
        "as a child (section 20 of the Children Act 1989, section 76 of the "
        "Social Services and Well-being (Wales) Act 2014 or, in Northern "
        "Ireland, Article 21 of the Children Order). In Scotland, one of these "
        "must have lasted past, or started after, their 16th birthday, and then "
        "ended: accommodation under section 25 of the Children (Scotland) Act "
        "1995, or a parental responsibilities or permanence order. A "
        "supervision requirement or compulsory supervision order counts if it "
        "continued after they turned 16, but not if it was made only because "
        "they committed an offence, or if it required them to live with a "
        "parent, guardian, relative or friend. Do not count age: "
        "housing_benefit_care_leaver_exception_applies tests it. Universal "
        "Credit's definition is narrower and has its own input, "
        "is_uc_care_leaver. The certified datasets do not record care leavers, "
        "so there this is false for everyone and population results leave the "
        "exception out. It is also separate from maintenance_loan_care_leaver, "
        "bursary_fund_16_to_19_in_care_or_care_leaver and "
        "is_excluded_from_benefits_under_leaving_care_act: setting one does "
        "not set the others."
    )
    definition_period = YEAR
    default_value = False
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/2",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/13D",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/2",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/14D",
    )
