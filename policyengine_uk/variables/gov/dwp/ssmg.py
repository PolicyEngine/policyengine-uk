from policyengine_uk.model_api import *
from policyengine_uk.variables.household.demographic.country import Country


class ssmg(Variable):
    label = "Sure Start Maternity Grant"
    documentation = (
        "The survey reports Sure Start Maternity Grant and Best Start Grant "
        "under the same benefit code. The model counts grants in Scotland "
        "through Best Start Grant from 2019-20. In 2018-19 a report in Scotland "
        "is taken as a Sure Start Maternity Grant claimed before Best Start "
        "Grant replaced it on 10 December 2018."
    )
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = GBP
    reference = [
        "https://www.legislation.gov.uk/uksi/2018/1138/article/3/made",
        "https://doc.ukdataservice.ac.uk/doc/9563/mrdoc/pdf/9563_frs_2024_25_benefits_documentation.pdf#page=5",
    ]

    def formula(person, period, parameters):
        reported_receipt = person("ssmg_reported", period) > 0
        return reported_receipt * parameters(period).gov.dwp.ssmg.rate

    def formula_2019(person, period, parameters):
        in_scotland = person.household("country", period) == Country.SCOTLAND
        return where(in_scotland, 0, ssmg.formula(person, period, parameters))
