from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.ssmg_reported import (
    first_delivery,
    saved_scottish_receipt,
)
from policyengine_uk.variables.household.demographic.country import Country


class ssmg(Variable):
    label = "Sure Start Maternity Grant"
    documentation = (
        "The survey reports Sure Start Maternity Grant and Best Start Grant "
        "under the same benefit code. The model counts grants in Scotland "
        "through Best Start Grant from 2019-20. In 2018-19 a positive "
        "Scottish receipt entered for that year pays the number of whole "
        "£500 grants reported, with a minimum of one and a maximum of one "
        "per baby in the first delivery or expected pregnancy. A reform "
        "changes the payment per grant."
    )
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = GBP
    reference = (
        "https://doc.ukdataservice.ac.uk/doc/9563/mrdoc/pdf/9563_frs_2024_25_benefits_documentation.pdf#page=5",
        "https://www.legislation.gov.uk/uksi/2018/1138/article/4",
        "https://www.legislation.gov.uk/uksi/2005/3061/regulation/5",
        "https://www.legislation.gov.uk/uksi/2005/3061/regulation/5A",
    )

    def formula(person, period, parameters):
        reported_receipt = person("ssmg_reported", period) > 0
        return reported_receipt * parameters(period).gov.dwp.ssmg.rate

    def formula_2018(person, period, parameters):
        in_scotland = person.household("country", period) == Country.SCOTLAND
        reported = saved_scottish_receipt(person, period)
        rate = parameters(period).gov.dwp.ssmg.rate
        # Regulation 5 values the historical receipt at the unreformed rate.
        legal_rate = parameters.current_law(period).gov.dwp.ssmg.rate
        grants = where(reported > 0, max_(1, np.floor(reported / legal_rate)), 0)
        # Regulation 5A(5)-(7) limits grants to babies of the same pregnancy.
        born = person.benunit.sum(first_delivery(person, period))
        expected = person.benunit("best_start_expected_babies", period)
        grants = min_(grants, where(born > 0, born, max_(1, expected)))
        return where(
            in_scotland, grants * rate, ssmg.formula(person, period, parameters)
        )

    def formula_2019(person, period, parameters):
        in_scotland = person.household("country", period) == Country.SCOTLAND
        return where(in_scotland, 0, ssmg.formula(person, period, parameters))
