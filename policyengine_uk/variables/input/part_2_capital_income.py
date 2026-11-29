from policyengine_uk.model_api import *
from policyengine_uk.utils.part_2_capital import PART_2_CAPITAL_SCHEDULES


class part_2_capital_income(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    unit = GBP
    quantity_type = FLOW
    label = "Income from Part 2 capital"
    reference = PART_2_CAPITAL_SCHEDULES
    documentation = (
        "Annual income from capital in Part II of the Pension Credit capital "
        "schedule and Part 2 of the pension-age Housing Benefit and pensioner "
        "Council Tax Reduction capital schedules. Include eligible life "
        "interests and liferents, rights to rent without a reversionary "
        "interest, annuities other than retirement pension income, and trust "
        "property. Report the income in its ordinary income variable as "
        "well. Use part_2_capital_income_in_private_pension for the share "
        "in private_pension_income. The means tests cap the rest at the "
        "person's positive miscellaneous, other investment, property, savings "
        "interest and dividend income. A dataset can tag qualifying FRS "
        "CHAMTTST in miscellaneous_income and PENTYPE 4 and 5 payments "
        "in private_pension_income, after checking that they meet the "
        "schedule's conditions. The tag defaults to nil."
    )
