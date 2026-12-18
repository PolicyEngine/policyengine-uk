from policyengine_uk.model_api import *
from policyengine_uk.utils.data_source import built_from_data
from policyengine_uk.utils.supplied_inputs import is_supplied_input
from policyengine_uk.variables.household.demographic.country import Country


class ssmg(Variable):
    label = "Sure Start Maternity Grant"
    documentation = (
        "A positive report signals receipt. For a household that supplies "
        "its location and an exact amount in current-law grants, the model "
        "pays each grant at the policy rate. Survey reports signal receipt "
        "only. The survey combines Sure Start and Best Start Grant under one "
        "code. The model counts Scottish awards through Best Start Grant "
        "from 2024."
    )
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2005/3061/regulation/5",
        "https://www.legislation.gov.uk/uksi/2005/3061/regulation/5A",
        "https://www.legislation.gov.uk/nisr/2005/506/regulation/5",
        "https://www.legislation.gov.uk/nisr/2005/506/regulation/5A",
        "https://doc.ukdataservice.ac.uk/doc/9563/mrdoc/pdf/9563_frs_2024_25_benefits_documentation.pdf#page=5",
    )

    def formula(person, period, parameters):
        reported = person("ssmg_reported", period)
        p = parameters(period)
        rate = p.gov.dwp.ssmg.rate
        receipt = reported > 0
        if built_from_data(person.simulation) or not is_supplied_input(
            person, "ssmg_reported", period, reported
        ):
            return receipt * rate

        # An omitted region defaults to London, even for a pooled report.
        household = person.simulation.populations["household"]
        located = is_supplied_input(
            household, "country", period, household("country", period)
        ) or is_supplied_input(household, "region", period, household("region", period))
        country = person.household("country", period)
        identifiable = (
            located & (country != Country.UNKNOWN) & (country != Country.SCOTLAND)
        )

        # A rate reform changes the payment, not the number of grants reported.
        grants, remainder = divmod(reported, p.baseline.gov.dwp.ssmg.rate)
        exact = identifiable & receipt & (remainder == 0)
        return where(exact, grants, receipt) * rate

    def formula_2024(person, period, parameters):
        in_scotland = person.household("country", period) == Country.SCOTLAND
        return where(in_scotland, 0, ssmg.formula(person, period, parameters))
