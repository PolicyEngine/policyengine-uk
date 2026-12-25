from policyengine_uk import Simulation
def test_print():
    P={"a":{"age":75,"aa_category":"HIGHER","state_pension":14000,"would_be_cared_for_by_carer_benefit_recipient_but_for_hospital_stay":True},"b":{"age":73,"aa_category":"HIGHER","state_pension":14000},"c":{"age":45,"is_blind":True,"receives_carer_support_payment":True},"d":{"age":43,"aa_category":"HIGHER","has_uc_award_with_carer_element":True}}
    s=Simulation(situation={"people":{k:{x:{2024:y} for x,y in {"has_uc_award_with_carer_element":False,**v}.items()} for k,v in P.items()},"benunits":{"f":{"members":["a","b"],"would_claim_uc":{2024:False}},"g":{"members":["c","d"],"would_claim_uc":{2024:False}}},"households":{"h":{"members":list(P),"country":{2024:"ENGLAND"},"region":{2024:"SOUTH_EAST"},"tenure_type":{2024:"OWNED_OUTRIGHT"},"council_tax":{2024:2000},"savings":{2024:0}}}})
    o=[(n,[round(float(x),2) for x in s.calculate(n,2024)]) for n in ("savings_credit","guarantee_credit","pension_credit","council_tax_reduction","council_tax_reduction_applicable_income","council_tax_reduction_applicable_amount","is_SP_age") if n in s.tax_benefit_system.variables]
    raise AssertionError(o)
