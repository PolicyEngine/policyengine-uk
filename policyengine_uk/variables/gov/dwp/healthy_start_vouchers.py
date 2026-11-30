from policyengine_uk.model_api import *
from policyengine_uk.utils.data_source import built_from_data


class healthy_start_vouchers(Variable):
    label = "Healthy Start vouchers"
    documentation = (
        "Annual Healthy Start food award. Data-built simulations use the "
        "existing reports. In household situations the model pays pregnancy "
        "entitlements to the eligible person and assigns child entitlements "
        "to the eldest claimant or partner in the benefit unit. An explicit "
        "report, including zero, takes precedence."
    )
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = GBP

    def formula_2015(person, period, parameters):
        simulation = person.simulation
        if built_from_data(simulation):
            # Let Core use a carried report or the input's default.
            return None
        holder = person.get_holder("healthy_start_vouchers")
        if simulation.tax_benefit_system.auto_carry_over_input_variables and any(
            report.start < period.start
            for report in holder.get_input_periods(simulation.branch_name)
        ):
            return None

        entitlement = person("healthy_start_entitlement", period)
        if not np.any(entitlement):
            return entitlement
        p = parameters(period).gov.dwp.healthy_start
        age = person("age", period)
        child = age < p.child_age_limit
        couple = person("is_claimant_or_partner", period)
        has_payee = person.benunit.any(couple)
        payee = couple & (person.get_rank(person.benunit, -age, condition=couple) == 0)
        child_payments = person.benunit.sum(entitlement * child)
        return where(child & has_payee, 0, entitlement) + child_payments * payee
