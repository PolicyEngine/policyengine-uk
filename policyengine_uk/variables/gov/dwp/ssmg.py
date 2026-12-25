from policyengine_uk.model_api import *
from policyengine_uk.variables.household.demographic.country import Country


class ssmg(Variable):
    label = "Sure Start Maternity Grant"
    documentation = (
        "The survey reports Sure Start Maternity Grant and Best Start Grant "
        "under the same benefit code. The model counts grants in Scotland "
        "through Best Start Grant from 2019-20, and in 2018-19 where the "
        "family gets Best Start Grant for a birth from 10 December 2018."
    )
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = GBP
    reference = "https://doc.ukdataservice.ac.uk/doc/9563/mrdoc/pdf/9563_frs_2024_25_benefits_documentation.pdf#page=5"

    def formula(person, period, parameters):
        reported_receipt = person("ssmg_reported", period) > 0
        return reported_receipt * parameters(period).gov.dwp.ssmg.rate

    def formula_2018(person, period, parameters):
        in_scotland = person.household("country", period) == Country.SCOTLAND
        best_start = person.benunit("best_start_pregnancy_and_baby_payment", period) > 0
        return where(
            in_scotland & best_start, 0, ssmg.formula(person, period, parameters)
        )

    def formula_2019(person, period, parameters):
        in_scotland = person.household("country", period) == Country.SCOTLAND
        return where(in_scotland, 0, ssmg.formula(person, period, parameters))
