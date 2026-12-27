from policyengine_uk.model_api import *


class ni_pip_supplementary_payment_weeks(Variable):
    value_type = int
    entity = Person
    label = "Weeks due for the Northern Ireland PIP supplementary payment"
    definition_period = YEAR
    default_value = 0
    documentation = (
        "Enter the qualifying weekly award dates in each tax year of the "
        "payment. The number belongs to the year it is entered for and is not "
        "carried to another year. One year is 52 weeks and one or two days, so "
        "at most 53 dates count, in two tax years in a row. Enter both years, "
        "because the second year pays only the dates the first year left. Count "
        "from the day after DLA or Part 2 payments end, up to one year from the "
        "start of Part 2 if applicable, otherwise from the start of Part 3. "
        "Exclude ineligible periods including absence, institutional stays and "
        "custody under regulations 23 to 30, but count the first four weeks of "
        "each. Count 13 weeks of an absence that was solely for medical "
        "treatment, by or under a person qualified to give it, of a condition "
        "that began before the person left Northern Ireland (regulation 25). "
        "An absence counts only if it was unlikely to last more than 52 weeks "
        "when it began. Exclude weeks covered by earlier "
        "Part 2 appeal payments. Count only weeks due at the entered loss. "
        "Leave out weeks after PIP ends or the loss falls below £10, and weeks "
        "at a revised rate after a decision increases PIP (regulation 12). "
        "Calculate those revised weeks separately with the new award. "
        "An annual uprating alone does not change the loss. Count only through "
        "31 March 2028."
    )
    reference = "https://www.legislation.gov.uk/nisr/2016/250/regulation/11"

    def formula(person, period, parameters):
        # With a formula, Core does not carry an earlier year's entry forward.
        return 0
