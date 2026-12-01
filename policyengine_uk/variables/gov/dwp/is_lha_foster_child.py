from policyengine_uk.model_api import *


class is_lha_foster_child(Variable):
    value_type = bool
    entity = Person
    label = "Foster child in the Universal Credit size criteria"
    documentation = (
        "The model uses the looked-after-child flag as a proxy for a foster "
        "placement with the renter. It counts people flagged as looked "
        "after who are under 18 and are neither claimant nor partner. "
        "Schedule 4 defines a foster child by their placement with a "
        "renter. The model uses the under-18 age limit for looked-after "
        "children here. Section 40 of the Welfare Reform Act 2012 defines "
        "a child for Universal Credit as someone under 16. The model "
        "excludes foster children aged 16 or 17 from their foster renter's "
        "non-dependants in the size criteria and includes them in the "
        "overnight care check. These are model conventions. The placement-law "
        "age limit and the definition of a child for Part 1 of the Welfare "
        "Reform Act are distinct. The looked-after flag leaves the identity "
        "of the placement carer unobserved."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/2",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/9",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/12",
        "https://www.legislation.gov.uk/ukpga/1989/41/section/105",
        "https://www.legislation.gov.uk/ukpga/2012/5/section/40",
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/4/paragraph/8",
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/4/paragraph/11",
    )

    def formula(person, period, parameters):
        return person("is_looked_after_child", period) & ~person(
            "is_claimant_or_partner", period
        )
