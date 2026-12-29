from policyengine_uk.model_api import *


class has_other_council_tax_discount_disregard(Variable):
    value_type = bool
    entity = Person
    label = "Disregarded for the council tax discount in another category"
    documentation = (
        "Whether this resident is disregarded for the council tax discount in "
        "a category that the model can't work out: one other than severe "
        "mental impairment, student or apprentice status, or an adult for "
        "whom their own benefit unit gets Child Benefit. Set it for an adult "
        "for whom someone in another benefit unit is entitled to Child "
        "Benefit. Resident carers, hospital and care "
        "home residents are examples. For a student or recent school leaver, "
        "set is_relevant_person_for_council_tax_exemption instead, which "
        "also decides whether the home is exempt; a student's own liability "
        "in England still follows council_tax_liability_disregard_category, and "
        "in Newham is_in_full_time_education as well. "
        "It stays "
        "false until a user or dataset sets it, once the category's full "
        "conditions are verified. It doesn't change who is liable. It also "
        "means that no non-dependant deduction is made for the person from "
        "another resident's Council Tax Reduction, except in Westminster's "
        "working-age scheme. For that rule, set it too for a "
        "student nurse, youth trainee, recent school leaver, care leaver or "
        "student's partner who is disregarded: the other inputs hold them "
        "together with students, whom the rule leaves out. An apprentice needs "
        "only is_apprentice and STUDENTS_ETC in "
        "council_tax_liability_disregard_category. Oxford's working-age scheme "
        "makes no deduction for any of these people, without this extra entry."
    )
    definition_period = YEAR
    default_value = False
    set_input = set_input_dispatch_by_period
    reference = (
        "https://www.legislation.gov.uk/ukpga/1992/14/schedule/1",
        "https://www.legislation.gov.uk/uksi/1992/552",
        "https://www.legislation.gov.uk/uksi/1992/1409",
        "https://www.legislation.gov.uk/wsi/2026/8/made",
        "https://www.legislation.gov.uk/uksi/2012/2885/schedule/1/paragraph/8",
    )
