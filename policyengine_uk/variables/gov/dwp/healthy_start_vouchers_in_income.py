from policyengine_uk.model_api import *
from policyengine_uk.utils.dates import grid_month, yyyymmdd_to_grid_months
from policyengine_uk.variables.household.demographic.country import Country


class healthy_start_vouchers_in_income(Variable):
    label = "Healthy Start vouchers counted in income and spending"
    documentation = (
        "The survey records Scottish Best Start Foods in the same field as "
        "Healthy Start vouchers. From 2020-21 the model includes Scottish Best "
        "Start Foods through its own programme and uses this variable for "
        "the remaining voucher amounts. In 2019-20, when Best Start Foods "
        "replaced the vouchers, it keeps only the share of the vouchers "
        "before 12 August 2019 for families in Scotland to which the model "
        "gives Best Start Foods."
    )
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = GBP
    reference = "https://doc.ukdataservice.ac.uk/doc/9367/mrdoc/pdf/9367_frs_2023-24_question_instructions_final.pdf#page=109"

    def formula(person, period, parameters):
        return person("healthy_start_vouchers", period)

    def formula_2019(person, period, parameters):
        in_scotland = person.household("country", period) == Country.SCOTLAND
        best_start_foods = person.benunit.sum(
            person.benunit.members("best_start_foods", period)
        )
        vouchers = person("healthy_start_vouchers", period)
        p = parameters(period).gov.social_security_scotland.best_start_foods
        share_before = (
            yyyymmdd_to_grid_months(p.start_date) - grid_month(period.start.year, 4)
        ) / MONTHS_IN_YEAR
        return where(
            in_scotland & (best_start_foods > 0),
            vouchers * share_before,
            vouchers,
        )

    def formula_2020(person, period, parameters):
        in_scotland = person.household("country", period) == Country.SCOTLAND
        return where(in_scotland, 0, person("healthy_start_vouchers", period))
