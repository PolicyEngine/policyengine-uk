from policyengine_uk.model_api import *
from policyengine_uk.utils.supplied_inputs import supplied_input, supplied_input_periods


class uc_young_adult_housing_costs_excluded(Variable):
    value_type = bool
    default_value = False
    entity = BenUnit
    definition_period = YEAR
    label = "Universal Credit young adult housing costs exclusion applies"
    documentation = (
        "Enter a separate answer for each tax year, by year and not by month. An "
        "omitted answer means false. In 2016–17 the model weights the five days from 1 April 2017 "
        "in Great Britain. "
        "Set only if the exclusion under Schedule 4 paragraphs 4A to 4C applies "
        "in every assessment period covered by the rule in that tax year "
        "(in 2018–19, in every assessment period until repeal). "
        "Leave unset if unsure, "
        "if the claimant turns 22, has protection from earlier earnings or "
        "housing support, or meets an exception in any month. "
        "Allow for rollout, previous housing support, all work-related "
        "requirements and exceptions including shared accommodation rules, "
        "family circumstances, expected hours and current or recent earnings. "
        "The model checks dates, country, claimant age, single claim status "
        "and responsibility for a child or qualifying young person."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2017/252/made",
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/4/2017-10-01",
    )

    def formula(benunit, period, parameters):
        # Core stores a multi-year answer as one period. Use it only within its span.
        name = "uc_young_adult_housing_costs_excluded"
        for span in reversed(supplied_input_periods(benunit, name)):
            if span.size > 1 and span.contains(period):
                return supplied_input(benunit, name, span)
        return False
