from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.ssmg_reported import saved_scottish_receipt
from policyengine_uk.variables.household.demographic.country import Country


class ssmg(Variable):
    label = "Sure Start Maternity Grant"
    documentation = (
        "The survey reports Sure Start Maternity Grant and Best Start Grant "
        "under the same benefit code. The model counts grants in Scotland "
        "through Best Start Grant from 2019-20. In 2018-19 a positive "
        "Scottish receipt entered for that year pays the number of whole "
        "grants reported, with a minimum of one."
    )
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = GBP
    reference = (
        "https://doc.ukdataservice.ac.uk/doc/9563/mrdoc/pdf/9563_frs_2024_25_benefits_documentation.pdf#page=5",
        "https://www.legislation.gov.uk/uksi/2018/1138/article/4",
        "https://www.legislation.gov.uk/uksi/2005/3061/regulation/5A",
    )

    def formula(person, period, parameters):
        reported_receipt = person("ssmg_reported", period) > 0
        return reported_receipt * parameters(period).gov.dwp.ssmg.rate

    def formula_2018(person, period, parameters):
        in_scotland = person.household("country", period) == Country.SCOTLAND
        reported = saved_scottish_receipt(person, period)
        rate = parameters(period).gov.dwp.ssmg.rate
        # Regulation 5A(5)-(7) allows more than one grant per pregnancy.
        grants = where(reported > 0, max_(1, np.floor(reported / rate)), 0)
        return where(
            in_scotland, grants * rate, ssmg.formula(person, period, parameters)
        )

    def formula_2019(person, period, parameters):
        in_scotland = person.household("country", period) == Country.SCOTLAND
        return where(in_scotland, 0, ssmg.formula(person, period, parameters))
