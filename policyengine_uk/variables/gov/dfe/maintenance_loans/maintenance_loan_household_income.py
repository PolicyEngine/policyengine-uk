from policyengine_uk.model_api import *


class maintenance_loan_household_income(Variable):
    value_type = float
    entity = Person
    label = "Maintenance loan assessed household income"
    documentation = (
        "Student Finance England-style household income for maintenance loan assessment. "
        "This can be set explicitly in simulations. By default, the model uses a proxy: "
        "dependent students (maintenance_loan_uses_sponsor_income) use sponsor income from a selected older household benefit unit, "
        "plus their own benefit-unit income; otherwise the model uses benefit-unit net income before Gift Aid adjustments."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2011/1986/schedule/4"

    def formula(person, period, parameters):
        sponsor_income = person("maintenance_loan_sponsor_income", period)
        benunit_income = person.benunit.sum(
            person.benunit.members("net_income", period)
        )
        return where(
            person("maintenance_loan_uses_sponsor_income", period),
            sponsor_income + benunit_income,
            benunit_income,
        )
