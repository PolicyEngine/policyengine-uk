from policyengine_uk.model_api import *
from policyengine_uk.utils.dates import birth_instant, yyyymmdd_to_grid_months
from policyengine_uk.utils.qualifying_week import qualifying_week


class child_winter_heating_payment(Variable):
    label = "Child Winter Heating Payment"
    documentation = (
        "One winter payment to each qualifying child or young person in "
        "Scotland. The model checks age during the week starting on the "
        "third Monday in September and uses annual disability award "
        "status as a proxy for qualifying-week entitlement. Cross-border "
        "residence and continued entitlement during a suspension of the "
        "qualifying award are not inferred."
    )
    value_type = float
    entity = Person
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ssi/2020/352/regulation/4",
        "https://www.mygov.scot/child-winter-heating-payment/who-can-get-child-winter-heating-payment",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.social_security_scotland.child_winter_heating_payment
        if p.amount == 0:
            return 0
        country = person.household("country", period)
        start, end = qualifying_week(period.start.year, 9, 3)
        youngest_birth = yyyymmdd_to_grid_months(int(end.strftime("%Y%m%d")))
        oldest_birth = yyyymmdd_to_grid_months(int(start.strftime("%Y%m%d"))) - (
            p.age_limit * MONTHS_IN_YEAR
        )
        birth = birth_instant(person, period)
        eligible_age = (birth > oldest_birth) & (birth <= youngest_birth)
        qualifying_award = (
            person("has_highest_dla_sc_award", period)
            | person("has_highest_cdp_care_award", period)
            | (p.pip_qualifies & person("has_enhanced_pip_dl_award", period))
            | person("has_enhanced_adp_daily_living_award", period)
        )
        return (
            (country == country.possible_values.SCOTLAND)
            & eligible_age
            & qualifying_award
        ) * p.amount
