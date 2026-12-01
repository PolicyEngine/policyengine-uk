from policyengine_uk.model_api import *
from policyengine_uk.utils.data_source import built_from_data
from policyengine_uk.utils.healthy_start import child_payee_index, sum_at_recipient
from policyengine_uk.utils.healthy_start_reports import (
    OMITTED,
    HealthyStartVoucherVariable,
    voucher_reports,
)


class healthy_start_vouchers(HealthyStartVoucherVariable):
    label = "Healthy Start vouchers"
    documentation = (
        "Annual Healthy Start food award. Household situations use reported "
        "awards, including zero, for each person who supplied an award. "
        "Otherwise, the model pays pregnancy and maternal awards to the "
        "beneficiary and routes child awards to the child's claimant. "
        "Data-built simulations use reported awards."
    )
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = GBP

    def formula(person, period, parameters):
        reports = voucher_reports(person, period)
        reported = reports != OMITTED
        if built_from_data(person.simulation):
            return where(reported, reports, 0)
        if np.all(reported):
            return reports

        entitlement = person("healthy_start_entitlement", period)
        if not np.any(entitlement):
            return where(reported, reports, entitlement)
        age = person("age", period)
        p = parameters(period).gov.dwp.healthy_start
        child_award = where((age >= 0) & (age < p.child_age_limit), entitlement, 0)
        if not np.any(child_award):
            return where(reported, reports, entitlement)
        payee = child_payee_index(person, period)
        payments = (
            entitlement - child_award + sum_at_recipient(person, payee, child_award)
        )
        return where(reported, reports, payments)
