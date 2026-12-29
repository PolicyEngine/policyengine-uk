from policyengine_uk.model_api import *


class firm_energy_levies_borne(Variable):
    label = "Energy bill levies borne by the firm"
    documentation = (
        "The levies on electricity and gas bills that the firm bears through "
        "its own energy bills: the Renewables Obligation, the Contracts for "
        "Difference and nuclear regulated asset base operational costs levies "
        "and the Green Gas Levy, at rates in law; the Assistance for Areas "
        "with High Electricity Distribution Costs charge and the Northern "
        "Ireland public service obligation, at published tariffs; and the "
        "Contracts for Difference supplier obligation, the Capacity Market "
        "charge, Feed-in Tariffs levelisation, the nuclear regulated asset "
        "base supplier obligation and the EII Support Levy, at rates the firm "
        "supplies. Suppliers are liable in law for the Great Britain levies "
        "and the Renewables Obligation (the Northern Ireland letters do not "
        "say who is liable for the public service obligation), and the firm "
        "bears the levies in its bill, so this is a term of firm_borne_tax, not of firm_tax or "
        "firm_only_tax. The supplier's obligation is not counted as well: the "
        "firm_supplier_obligation_ variables are memo lines in no total. "
        "Households carry no levies in the model, so a reform to a levy moves "
        "firms only."
    )
    entity = Firm
    definition_period = YEAR
    value_type = float
    unit = GBP
    adds = [
        "firm_renewables_obligation_borne",
        "firm_cfd_operational_costs_levy_borne",
        "firm_nuclear_rab_operational_costs_levy_borne",
        "firm_green_gas_levy_borne",
        "firm_cfd_supplier_obligation_borne",
        "firm_capacity_market_charge_borne",
        "firm_fit_levelisation_borne",
        "firm_nuclear_rab_supplier_obligation_borne",
        "firm_eii_support_levy_borne",
        "firm_aahedc_charge_borne",
        "firm_ni_public_service_obligation_borne",
    ]
