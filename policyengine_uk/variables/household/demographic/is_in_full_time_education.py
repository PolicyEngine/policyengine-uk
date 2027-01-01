from policyengine_uk.model_api import *


class is_in_full_time_education(Variable):
    value_type = bool
    entity = Person
    label = "On a full-time course of education or training"
    documentation = (
        "Whether this person undertakes a full-time course of study or "
        "training, including the vacations within the course. It stays false "
        "until a user or dataset sets it, and no formula derives it. It "
        "records only that the course is full-time: the model reads the level "
        "from current_education and in_HE, and reads this input for Universal "
        "Credit's condition that a claimant is not receiving education "
        "(uc_receiving_education). It also exempts an adult from the deduction "
        "that a non-dependant takes off a Support for Mortgage Interest loan. "
        "This exemption matters when the owner has entered qualifying debt in "
        "support_for_mortgage_interest_loan_capital and receives Pension Credit "
        "or an older benefit (Income Support, income-based JSA or income-related "
        "ESA). For this deduction, enter true only if the adult studies full "
        "time for the whole tax year. Otherwise leave it false. Where the loan "
        "shares the deduction with Pension Credit housing costs, a trainee or a "
        "pupil can bring it all the same. "
        "In Scotland a full-time student normally cannot claim ordinary "
        "working-age Council Tax Reduction unless an exception applies. "
        "Someone who stopped studying with their college's or university's "
        "consent, because of illness or caring, stays a student until they "
        "recover or stop caring. From then on, for up to a year, enter false "
        "if they can't get a grant or student loan for that time. In Council "
        "Tax Reduction that ends when they return, or earlier on the day from "
        "which the college or university agrees that they may return. In "
        "Universal Credit it ends when they return."
    )
    definition_period = YEAR
    set_input = set_input_dispatch_by_period
    default_value = False
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/12",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/13",
    )
