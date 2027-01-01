from policyengine_uk.model_api import *


class smi_esa_assessment_phase(Variable):
    value_type = bool
    entity = Person
    label = "In the ESA assessment phase for Support for Mortgage Interest"
    documentation = (
        "Enter true for a non-dependant in the assessment phase of income-related "
        "Employment and Support Allowance. Enter true only if it holds for the "
        "whole tax year or, in 2026-27, until ESA ends. Otherwise leave it "
        "false. It applies only to the year it is entered for: the phase "
        "normally lasts 13 weeks, so enter it again if it goes on. Leave false for the "
        "work-related activity group or the support group. If omitted, the "
        "under-25 ESA exemption does not apply and the deduction normally "
        "applies. Where the loan shares the deduction with Pension Credit housing "
        "costs, the rules of Pension Credit decide and this entry isn't read. "
        "If both families stay on older benefits, enter "
        "would_claim_uc as false for both families. Otherwise the model can "
        "move them to Universal "
        "Credit, and an under-25 on it without earnings is exempt."
    )
    definition_period = YEAR
    default_value = False
    reference = (
        "https://www.legislation.gov.uk/uksi/1987/1967/schedule/3/paragraph/18",
        "https://www.legislation.gov.uk/uksi/1996/207/schedule/2/paragraph/17",
        "https://www.legislation.gov.uk/uksi/2008/794/schedule/6/paragraph/19",
        "https://www.legislation.gov.uk/uksi/2002/1792/schedule/II/paragraph/14",
    )
