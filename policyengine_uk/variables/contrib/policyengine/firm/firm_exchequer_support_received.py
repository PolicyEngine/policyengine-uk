from policyengine_uk.model_api import *


class firm_exchequer_support_received(Variable):
    label = "Support the firm receives from the Exchequer"
    documentation = (
        "Grants and payments the firm receives from UK, Scottish, Welsh or "
        "Northern Ireland government money, or from another public body, "
        "including the European Commission for Horizon Europe: farm payments, "
        "bus grants, hiring and apprenticeship payments, vehicle and energy "
        "grants, and disease compensation. It is support, not a relief: it is "
        "never subtracted from any tax total, and reliefs and payable tax "
        "credits are not in it. Payments the state makes for a service the "
        "firm provides are revenue and sit in firm_public_service_income "
        "instead. Some terms are computed from published rates and some are "
        "amounts supplied for the firm; each term's documentation says which. "
        "It is not a term of gov_spending. To add a scheme, add its variable "
        "to the list."
    )
    entity = Firm
    definition_period = YEAR
    value_type = float
    unit = GBP
    adds = [
        "firm_access_to_work_receipt",
        "firm_adult_social_care_training_fund_receipt",
        "firm_animal_health_and_welfare_pathway_receipt",
        "firm_apprenticeship_incentive_receipt",
        "firm_boiler_upgrade_scheme_receipt",
        "firm_bovine_tb_compensation_receipt",
        "firm_bsog_plus_receipt",
        "firm_bsog_receipt",
        "firm_business_energy_scotland_cashback_receipt",
        "firm_capital_grants_receipt",
        "firm_countryside_stewardship_higher_tier_receipt",
        "firm_countryside_stewardship_receipt",
        "firm_delinked_payment_receipt",
        "firm_depot_charging_scheme_receipt",
        "firm_early_years_degree_apprenticeship_grant_receipt",
        "firm_eii_indirect_cost_compensation_receipt",
        "firm_electric_car_grant_receipt",
        "firm_england_fruit_vegetable_aid_receipt",
        "firm_england_woodland_creation_offer_receipt",
        "firm_farming_equipment_and_technology_fund_receipt",
        "firm_fmd_swine_fever_compensation_receipt",
        "firm_foundation_trainee_pharmacist_grant_receipt",
        "firm_gift_aid_small_donations_top_up_receipt",
        "firm_higher_level_stewardship_receipt",
        "firm_higher_tier_capital_grants_receipt",
        "firm_jobs_guarantee_receipt",
        "firm_landlord_chargepoint_grant_receipt",
        "firm_lfass_receipt",
        "firm_network_support_grant_receipt",
        "firm_ni_beef_carbon_reduction_receipt",
        "firm_ni_farm_sustainability_payment_receipt",
        "firm_ni_farming_with_nature_receipt",
        "firm_ni_farming_with_nature_transition_receipt",
        "firm_ni_forest_expansion_receipt",
        "firm_ni_fruit_vegetable_aid_receipt",
        "firm_ni_non_domestic_rhi_receipt",
        "firm_ni_protein_crop_receipt",
        "firm_ni_small_woodland_grant_receipt",
        "firm_ni_suckler_cow_receipt",
        "firm_ni_sustainable_farming_investment_receipt",
        "firm_ni_tb_compensation_receipt",
        "firm_non_domestic_rhi_receipt",
        "firm_other_culture_media_sport_grants_receipt",
        "firm_other_energy_climate_grants_receipt",
        "firm_other_farming_fishing_grants_receipt",
        "firm_other_housing_places_grants_receipt",
        "firm_other_innovation_industry_grants_receipt",
        "firm_other_transport_grants_receipt",
        "firm_plug_in_truck_grant_receipt",
        "firm_plug_in_van_grant_receipt",
        "firm_poultry_biosecurity_review_receipt",
        "firm_poultry_disease_compensation_receipt",
        "firm_research_block_grant_receipt",
        "firm_reservist_cost_award_receipt",
        "firm_reservist_sme_payment_receipt",
        "firm_scotland_agri_environment_climate_receipt",
        "firm_scotland_basic_payment_receipt",
        "firm_scotland_crofting_agricultural_grant_receipt",
        "firm_scotland_employer_recruitment_incentive_receipt",
        "firm_scotland_forestry_grant_receipt",
        "firm_scotland_fruit_vegetable_aid_receipt",
        "firm_scotland_greening_receipt",
        "firm_scotland_tb_compensation_receipt",
        "firm_scottish_suckler_beef_receipt",
        "firm_scottish_upland_sheep_receipt",
        "firm_sfi_receipt",
        "firm_smart_receipt",
        "firm_wales_disabled_apprentice_incentive_receipt",
        "firm_wales_organic_maintenance_receipt",
        "firm_wales_react_plus_receipt",
        "firm_wales_tb_compensation_receipt",
        "firm_welsh_basic_payment_receipt",
        "firm_welsh_sfs_optional_collaborative_receipt",
        "firm_welsh_sfs_universal_receipt",
        "firm_wheelchair_accessible_vehicle_grant_receipt",
        "firm_woodland_creation_planning_grant_receipt",
        "firm_woodland_management_plan_receipt",
        "firm_woodland_tree_health_receipt",
        "firm_workplace_charging_scheme_receipt",
        "firm_youth_jobs_grant_receipt",
    ]
