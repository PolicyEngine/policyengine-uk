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
        "Gross annual receipts from capital in Part II of the Pension Credit capital "
        "schedule and Part 2 of the pension-age Housing Benefit and pensioner "
        "Council Tax Reduction capital schedules. Include eligible life "
        "interests and liferents, rights to rent without a reversionary "
        "interest, annuities other than retirement pension income, and trust "
        "property. Report the income in its ordinary income variable as "
        "well. Use part_2_capital_income_in_private_pension for the share "
        "in private_pension_income. The means tests cap the rest at the "
        "person's positive miscellaneous, other investment, property, savings "
        "interest and dividend income. Report separate payment disregards "
        "in part_2_capital_income_disregarded. A dataset needs records that "
        "identify Part 2 receipts and value the capital. The tag defaults to nil. "
        "On their general pensioner routes, GB Housing Benefit and pensioner "
        "Council Tax Reduction apply the £10,000 rule to tagged non-retirement "
        "annuity receipts. This reads Schedule 5 paragraph 24 and its "
        "equivalents as reaching income under head (d). DWP guidance leaves "
        "that interpretation open."
    )
