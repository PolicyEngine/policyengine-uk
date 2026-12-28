from policyengine_uk.model_api import *


class firm_public_service_income(Variable):
    label = "Income from services the firm sells to the state (memo)"
    documentation = (
        "A memo of what the state pays the firm for services it provides: "
        "concessionary travel and fare cap reimbursements, funded early years "
        "places, NHS pharmacy, dental, optical and nursing-care fees, and "
        "similar. These are sales, not support, so they are kept out of "
        "firm_support_received, and they are not added to any total. Some "
        "terms are computed from published national rates and some are "
        "amounts supplied for the firm; each term's documentation says which."
    )
    entity = Firm
    definition_period = YEAR
    value_type = float
    unit = GBP
    adds = [
        "firm_adult_social_care_council_fee_income",
        "firm_air_discount_scheme_income",
        "firm_community_pharmacy_income",
        "firm_early_years_supplement_income",
        "firm_england_16_to_19_funding_income",
        "firm_england_adult_skills_fund_income",
        "firm_england_bus_fare_cap_income",
        "firm_england_concessionary_travel_income",
        "firm_england_early_years_entitlement_income",
        "firm_england_nhs_education_training_income",
        "firm_england_nhs_treatment_income",
        "firm_england_wales_legal_aid_income",
        "firm_gp_practice_nhs_income",
        "firm_higher_education_teaching_grant_income",
        "firm_nhs_dental_contract_income",
        "firm_nhs_nursing_care_income",
        "firm_nhs_sight_test_income",
        "firm_ni_community_pharmacy_income",
        "firm_ni_dental_income",
        "firm_ni_eye_care_income",
        "firm_ni_gp_practice_nhs_income",
        "firm_ni_legal_aid_income",
        "firm_ni_pre_school_income",
        "firm_other_public_service_contract_income",
        "firm_scotland_bus_fare_cap_income",
        "firm_scotland_community_pharmacy_income",
        "firm_scotland_concessionary_travel_income",
        "firm_scotland_early_learning_childcare_income",
        "firm_scotland_free_personal_nursing_care_income",
        "firm_scotland_gp_practice_nhs_income",
        "firm_scotland_legal_aid_income",
        "firm_scotland_nhs_dental_income",
        "firm_scotland_nhs_eye_care_income",
        "firm_training_provider_public_funding_income",
        "firm_transport_service_contract_income",
        "firm_wales_childcare_offer_income",
        "firm_wales_community_pharmacy_income",
        "firm_wales_gp_practice_nhs_income",
        "firm_wales_nhs_dental_income",
        "firm_wales_nhs_eye_care_income",
    ]
