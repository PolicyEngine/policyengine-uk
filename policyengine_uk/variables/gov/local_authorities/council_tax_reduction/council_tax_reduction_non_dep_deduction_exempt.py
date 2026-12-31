from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction._national_non_dependants import (
    household_head_family_is_pensioner,
    non_dep_deduction_exempt,
)


class council_tax_reduction_non_dep_deduction_exempt(Variable):
    value_type = bool
    entity = Person
    label = "Exempt from national Council Tax Reduction non-dependant deductions"
    documentation = (
        "Modelled exemptions in the England pensioner, Scottish and Welsh "
        "schemes: a full-time student; a non-dependant on Income Support, "
        "income-based JSA, income-related ESA or State Pension Credit (any "
        "age), and in Scotland's working-age scheme from April 2022 one whose "
        "partner is on Income Support, income-based JSA or income-related ESA "
        "and who is not on Universal Credit; an adult for whom someone else is "
        "entitled to child benefit (LGFA 1992 Sch 1 para 3); one who is "
        "disregarded for the council tax discount as severely mentally "
        "impaired (council_tax_liability_disregard_category) or in a category "
        "entered in has_other_council_tax_discount_disregard, such as a "
        "resident carer; from the year "
        "each scheme added it, one entitled to Universal Credit calculated on "
        "no earned income; a hospital patient of more than 52 weeks "
        "(is_hospital_patient_for_over_52_weeks or "
        "hospital_linked_stays_exceed_52_weeks); and, except in Wales, the "
        "applicant's son, daughter "
        "or step-child who is away on armed forces operations "
        "(is_away_on_armed_forces_operations). Welsh councils deduct for "
        "members of the ESA "
        "work-related activity group; with no ESA group input, the model "
        "exempts every income-related ESA recipient. STUDENTS_ETC alone does "
        "not exempt, because the schemes leave out students to whom LGFA 1992 "
        "Sch 1 para 4 refers and that category also holds apprentices, student "
        "nurses and youth trainees. With is_apprentice it exempts, too. For "
        "student nurses and youth trainees enter "
        "has_other_council_tax_discount_disregard. Not modelled: "
        "youth training allowances and a normal home elsewhere. "
        "The model has no course end date, so enter "
        "has_other_council_tax_discount_disregard for the English Class C "
        "disregard through 31 October for people under 20 who finish a "
        "qualifying or full-time course between 1 May and 31 October "
        "(SI 1992/552 regulation 3)."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2012/2885/schedule/1/paragraph/8",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/1/paragraph/3",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/6/paragraph/5",
        "https://www.legislation.gov.uk/ssi/2012/319/regulation/48",
        "https://www.legislation.gov.uk/ssi/2021/249/regulation/90",
        "https://www.legislation.gov.uk/ssi/2021/249/regulation/4",
        "https://www.legislation.gov.uk/ukpga/1992/14/schedule/1",
        "https://www.legislation.gov.uk/uksi/1992/552/regulation/3",
        "https://www.legislation.gov.uk/wsi/2026/8/made",
    )

    def formula(person, period, parameters):
        # Under the scheme of the household head's family; each applicant's
        # deductions use its own scheme (council_tax_reduction_non_dep_deductions).
        return non_dep_deduction_exempt(
            person,
            period,
            parameters,
            household_head_family_is_pensioner(person, period),
        )
