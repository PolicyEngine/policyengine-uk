from policyengine_uk.model_api import *
from policyengine_uk.utils.entries_for_one_year import calculate_without_carrying_over


class new_residential_lease_rent_net_present_value_reported(Variable):
    label = "Reported net present value of the rent under a residential lease granted this year"
    documentation = (
        "The net present value of the rent under a residential lease "
        "granted to the household this year, where it is known. It replaces "
        "the value worked out from rent and the term. Give it if "
        "the rent changes during the term, or if this year's "
        "rent covers only part of a year or another tenancy as well. Add up "
        "the rent the law counts for each year of the term, divided by 1.035 "
        "once for the first year, twice for the second, and so on. "
        "Under Finance Act 2003 Schedule 17A paragraph 7A and Welsh Schedule "
        "6 paragraph 11, the first five years end at the review date if the "
        "first rent adjustment is uncertain and takes effect five years after "
        "a specified date in the three months before the term begins. "
        "Stamp Duty Land Tax counts the rent "
        "due for the first five years. For every later year it counts the "
        "highest rent due for any 12 months in a row in those five years, "
        "whatever the lease says. For example, a 10-year lease at £40,000 a "
        "year for five years and £80,000 a year after that is worth "
        "£332,664.21. "
        "Disregard an adjustment, up or down, that only follows the retail "
        "prices index. If a rent "
        "that counts isn't known yet, use a reasonable estimate of it. For "
        "example, a two-year lease at £80,000 a year, whose rent rises to "
        "£84,000 in the second year only with the retail prices index, is "
        "worth £151,975.54, as if the rent had stayed at £80,000. "
        "The model charges no tax on the rent of a home in "
        "Scotland from 2015 or in Wales from 2018, when Land and Buildings "
        "Transaction Tax and Land Transaction Tax took over there. "
        "A six-month lease with £200,000 of rent in all is worth "
        "£200,000 / 1.035 = £193,236.72. Zero is a reported value. The "
        "default of -1, like any negative amount, means that none is "
        "reported. The value belongs to the year it is entered for and "
        "doesn't carry into later years. For a continuation, report the "
        "extended value in the grant year with the value already charged."
    )
    entity = Household
    definition_period = YEAR
    calculate_output = calculate_without_carrying_over
    value_type = float
    default_value = -1
    unit = GBP
    quantity_type = STOCK
    reference = (
        "https://www.legislation.gov.uk/ukpga/2003/14/schedule/5/paragraph/3",
        "https://www.legislation.gov.uk/ukpga/2003/14/schedule/17A/paragraph/7",
        "https://www.legislation.gov.uk/ukpga/2003/14/schedule/17A/paragraph/7A",
        "https://www.legislation.gov.uk/anaw/2017/1/schedule/6/paragraph/11",
        "https://www.legislation.gov.uk/asp/2013/11/schedule/19/paragraph/6",
        "https://www.legislation.gov.uk/asp/2013/11/schedule/19/paragraph/13",
        "https://www.legislation.gov.uk/anaw/2017/1/schedule/6/paragraph/10",
        "https://www.legislation.gov.uk/anaw/2017/1/schedule/6/paragraph/31",
    )
