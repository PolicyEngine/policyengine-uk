from policyengine_uk.model_api import *


class pension_credit_eligible_housing_costs(Variable):
    value_type = float
    entity = BenUnit
    label = "Eligible housing costs for Pension Credit"
    definition_period = YEAR
    unit = GBP
    default_value = 0
    reference = (
        "https://www.legislation.gov.uk/uksi/2002/1792/schedule/II/paragraph/13",
        "https://www.legislation.gov.uk/uksi/2002/1792/schedule/II/paragraph/14",
    )
    documentation = (
        "The family's own yearly share of the housing costs that Pension Credit "
        "can meet (State Pension Credit Regulations 2002, Schedule II, paragraph "
        "13), such as eligible service charges and ground rent on a long lease. "
        "Enter them after the exclusions in paragraph 13 and before any deduction "
        "for other adults in the home. Leave out rent that Housing Benefit covers, "
        "fuel and other ineligible services, repairs and improvements, mortgage "
        "interest, and water charges in a Crown tenant's payments. Costs waived "
        "because the claimant paid for the landlord's repairs count for up to 8 "
        "weeks. The model doesn't take the amount from "
        "housing_service_charges, which can include repairs. "
        "Enter each joint owner's or joint tenant's own share for their own "
        "family. Families with eligible costs or qualifying mortgage debt "
        "share each deduction in proportion to costs plus interest on capped "
        "debt before excess income, separately for each interest rate. "
        "The model makes the deductions in paragraph 14 itself. Use "
        "pension_credit_non_dependant_exception for people it can't recognise as "
        "exempt. Enter a pupil of 18 or 19 in the benefit unit of whoever is "
        "responsible for them: a pupil in any other benefit unit can bring a "
        "deduction. Don't list in the household someone who has been in hospital "
        "for more than 52 weeks, or list them and use "
        "is_hospital_patient_for_over_52_weeks or "
        "hospital_linked_stays_exceed_52_weeks. Don't list someone who is in "
        "prison, and enter a separate household "
        "for someone who shares only a bathroom, lavatory or hallway. A husband "
        "or wife who doesn't count as the claimant's partner, for example because "
        "of immigration control, needs a benefit unit of their own. "
        "Enter is_blind for the 28 weeks after someone stops being certified as "
        "blind, and enter constant attendance allowance as attendance_allowance. "
        "If the claimant also has a Support for Mortgage Interest loan, enter "
        "the costs before deductions. The model takes the loan's proportional "
        "share off the loan and the balance off these costs (paragraph 14(2A))."
    )
