from policyengine_uk.model_api import *


class widowed_parents_allowance_assessed_conditions_met(Variable):
    value_type = bool
    entity = Person
    label = "Meets the other conditions for Widowed Parent's Allowance"
    documentation = (
        "Whether, in the weeks entered as payable, this person: is entitled "
        "to Child Benefit for a child of theirs and the partner who died, for "
        "a child that partner was entitled to it for just before the death, "
        "or, if the two were living together, for a child the survivor was "
        "entitled to it for then; or is pregnant by that partner, or from "
        "fertility treatment before the death. This person must also be under "
        "State Pension age, must not have married, formed a civil partnership "
        "or started living with a new partner, and must have claimed in time. "
        "The partner must have paid enough National Insurance contributions "
        "in one tax year or, if the two were married or civil partners, have "
        "died because of an accident at work or a disease caused by work. The "
        "model tests the date of death itself."
    )
    definition_period = YEAR
    default_value = False
    reference = (
        "https://www.legislation.gov.uk/ukpga/1992/4/section/39A",
        "https://www.legislation.gov.uk/ukpga/1992/4/schedule/3/paragraph/5",
        "https://www.legislation.gov.uk/ukpga/1992/4/section/60",
        "https://www.gov.uk/widowed-parents-allowance",
    )
