from policyengine_uk.model_api import *


class CouncilTaxLiabilityDisregardCategory(Enum):
    UNKNOWN = "Statutory disregard not established"
    NOT_DISREGARDED = "Verified not disregarded under Schedule 1 paragraph 2 or 4"
    SEVERELY_MENTALLY_IMPAIRED = "Qualified Schedule 1 paragraph 2 disregard"
    STUDENTS_ETC = "Qualified Schedule 1 paragraph 4 disregard"


class council_tax_liability_disregard_category(Variable):
    value_type = Enum
    possible_values = CouncilTaxLiabilityDisregardCategory
    default_value = CouncilTaxLiabilityDisregardCategory.UNKNOWN
    entity = Person
    label = "Qualified council tax disregard"
    definition_period = YEAR
    set_input = set_input_dispatch_by_period
    documentation = (
        "Verified qualification for the applicable year's LGFA 1992 "
        "Schedule 1 paragraph 2 or 4 discount disregard, used for English "
        "section 6(4) primary liability and section 9 partner liability. "
        "SEVERELY_MENTALLY_IMPAIRED requires permanent severe impairment, "
        "medical certification and the prescribed qualifying conditions, "
        "including the applicable benefit or alternative route in article 3 "
        "of SI 1992/548. STUDENTS_ETC requires the complete applicable "
        "article 4 and Schedule 1 conditions: qualifying students, foreign "
        "language assistants, apprentices, student nurses or youth trainees. "
        "For example, the full-time course route also tests establishment, "
        "duration, weeks, hours and work-experience conditions. Education "
        "stage, in_HE, in_FE, full-time study, UC education status or a "
        "disability receipt alone does not prove qualification. "
        "NOT_DISREGARDED records verified absence of those disregards. "
        "UNKNOWN is the default: no classification is imputed, except that a "
        "tenant entered as a full-time student in a shared Newham home isn't "
        "liable. A primary "
        "group is reduced only when every primary member's category is "
        "known and the group contains both disregarded and ordinary "
        "members. All-disregarded primary groups retain their liability. "
        "An UNKNOWN non-primary partner keeps the existing inclusion "
        "assumption. The annual category describes the whole modeled year "
        "and supplied values carry forward until updated. It also leaves the "
        "person out of the council tax discount count through "
        "is_disregarded_for_council_tax_discount; in Scotland "
        "(SSI 2003/176), and in Wales from April 2026 (WSI 2026/8 "
        "regulations 10 and 12), verify the status under that nation's own "
        "instruments. Wales has had no youth trainee category since April "
        "2003. SEVERELY_MENTALLY_IMPAIRED also counts in "
        "is_council_tax_exempt_dwelling, in England, Wales and Scotland. "
        "STUDENTS_ETC does not, because it includes people the exemption "
        "leaves out: set is_relevant_person_for_council_tax_exemption too. "
        "SEVERELY_MENTALLY_IMPAIRED also means that no non-dependant deduction "
        "is made for the person from another resident's Council Tax Reduction, "
        "except in Westminster's working-age scheme. STUDENTS_ETC alone does "
        "so only in Oxford's working-age scheme. With is_apprentice it does so "
        "everywhere but in Westminster's working-age scheme: see has_other_council_tax_discount_disregard. "
        "In a shared Newham home the category also decides who is liable when "
        "the residents' interests aren't all known. "
        "The category does not change a benefit "
        "scheme's student exclusion, or liability outside England."
    )
    reference = (
        "https://www.legislation.gov.uk/ukpga/1992/14/section/6",
        "https://www.legislation.gov.uk/ukpga/1992/14/section/9",
        "https://www.legislation.gov.uk/ukpga/1992/14/schedule/1/paragraph/2",
        "https://www.legislation.gov.uk/ukpga/1992/14/schedule/1/paragraph/4",
        "https://www.legislation.gov.uk/uksi/1992/548/article/3",
        "https://www.legislation.gov.uk/uksi/1992/548/article/4",
        "https://www.legislation.gov.uk/uksi/1992/548/schedule/1",
    )
