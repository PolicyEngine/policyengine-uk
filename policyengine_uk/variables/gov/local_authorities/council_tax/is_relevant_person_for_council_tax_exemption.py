from policyengine_uk.model_api import *


class is_relevant_person_for_council_tax_exemption(Variable):
    value_type = bool
    entity = Person
    label = "Student or similar for the council tax exemption"
    documentation = (
        "Whether this person is a student, or someone treated like one, when "
        "deciding if their home is exempt from council tax. It is false until "
        "a user or dataset sets it, once the full conditions are verified: "
        "education stage alone doesn't prove them. It covers:\n"
        "- a student: someone on a full-time or qualifying course of "
        "education, or a foreign language assistant. Apprentices, student "
        "nurses and youth trainees are not included, although "
        "council_tax_liability_disregard_category puts them in STUDENTS_ETC;\n"
        "- a student's spouse, civil partner or dependant who is not a British "
        "citizen and whose leave bars paid work or benefits (Scotland's "
        "paragraph 10 names a spouse or dependant only);\n"
        "- a school or college leaver under 20, from May to October in the "
        "year they leave;\n"
        "- a care leaver, in Scotland (aged 18 to 25, from 1 April 2018) and "
        "Wales (aged 24 or under, from 1 April 2019) but not in England.\n\n"
        "It affects the exemption only. Everyone in this list is also "
        "disregarded for the discount, which has its own inputs, so set "
        "those too where the person lives with someone who counts.\n\n"
        "The law tests each day, but the model applies the status to the "
        "whole year."
    )
    definition_period = YEAR
    default_value = False
    set_input = set_input_dispatch_by_period
    reference = (
        "https://www.legislation.gov.uk/uksi/1992/558/article/3",
        "https://www.legislation.gov.uk/wsi/2026/8/regulation/29/made",
        "https://www.legislation.gov.uk/uksi/1997/728/schedule/1",
        "https://www.legislation.gov.uk/ssi/2018/45/made",
        "https://www.legislation.gov.uk/wsi/2019/432/made",
    )
