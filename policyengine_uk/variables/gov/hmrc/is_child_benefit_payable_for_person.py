from policyengine_uk.model_api import *


class is_child_benefit_payable_for_person(Variable):
    value_type = bool
    entity = Person
    label = "Child Benefit is payable for this person"
    documentation = (
        "Whether the benefit unit's Child Benefit includes an amount for this "
        "person: they are its child or qualifying young person, they are not "
        "a foster child, and Child Benefit is not barred by remunerative "
        "work. No one is entitled to Child Benefit for a child in the care of "
        "a local authority (SSCBA 1992 Sch 9 para 1(c); Child Benefit "
        "(General) Regulations 2006 reg. 18), and the eight weeks and the "
        "days at home that reg. 16(1) allows do not help a foster carer whom "
        "the authority pays (reg. 16(3)). So a person flagged "
        "is_looked_after_by_local_authority, which means placed with this "
        "family, and under 18 brings no Child Benefit. A child placed for "
        "adoption (is_placed_for_adoption) still does: they are excluded only "
        "while the authority pays for their keep (reg. 16(4)), which is not "
        "an input. Child Benefit is not "
        "payable for a qualifying young person 'by virtue of' the terminal "
        "date rule for any week they are in remunerative work (Child Benefit "
        "(General) Regulations 2006 reg. 7(3)). So a young person who "
        "qualifies only through the terminal date, and works 24 hours or "
        "more a week, stays a qualifying young person (and a Housing Benefit "
        "young person) but brings no Child Benefit. One who also meets "
        "another condition is paid through that one (reg. 2(2))."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/ukpga/1992/4/schedule/9",
        "https://www.legislation.gov.uk/uksi/2006/223/regulation/2",
        "https://www.legislation.gov.uk/uksi/2006/223/regulation/7",
        "https://www.legislation.gov.uk/uksi/2006/223/regulation/16",
        "https://www.legislation.gov.uk/uksi/2006/223/regulation/18",
    )

    def formula(person, period, parameters):
        another_condition = (
            (
                person(
                    "meets_qualifying_young_person_education_or_training_condition_for_child_benefit",
                    period,
                )
                & person(
                    "meets_qualifying_young_person_entry_condition_for_child_benefit",
                    period,
                )
            )
            | person("is_before_first_september_following_16th_birthday", period)
            | person(
                "meets_qualifying_young_person_extension_period_condition_for_child_benefit",
                period,
            )
        )
        only_through_terminal_date = (
            person("is_qualifying_young_person_for_child_benefit", period)
            & ~person("is_child_for_child_benefit", period)
            & ~another_condition
        )
        barred = only_through_terminal_date & person(
            "is_in_remunerative_work_for_child_benefit", period
        )
        return (
            person("is_child_or_qualifying_young_person_for_child_benefit", period)
            & ~barred
            & ~person("is_looked_after_child", period)
        )
