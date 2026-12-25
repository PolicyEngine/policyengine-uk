import hashlib, itertools
import numpy as np, pytest
from policyengine_uk import Simulation
VARS="gift_aid_grossed_up income_tax marriage_allowance marriage_allowance_transferable_amount ni_class_1_employee_primary ni_class_1_employee_additional ni_class_1_employee ni_class_4_main ni_class_4_maximum ni_class_4 esa_exempt_work_earnings uc_minimum_income_floor_national_insurance salary_sacrifice_pension_ni_employee uc_tariff_income pension_credit_deemed_income esa_income_tariff_income jsa_income_tariff_income income_support_tariff_income housing_benefit_tariff_income council_tax_reduction_tariff_income universal_credit pension_credit housing_benefit council_tax_reduction CB_HITC household_net_income".split()
@pytest.mark.parametrize("year",[2015,2018,2020,2022,2023,2024,2025,2026,2028])
def test_bits(year):
    r=np.random.default_rng(7); P,B,H={}, {}, {}
    places=[("ENGLAND","MAIDSTONE"),("ENGLAND","MERTON"),("ENGLAND","NEWHAM"),("ENGLAND","OXFORD"),("ENGLAND","WESTMINSTER"),("ENGLAND","KINGSTON_UPON_THAMES"),("WALES","CARDIFF"),("SCOTLAND","GLASGOW_CITY"),("NORTHERN_IRELAND","BELFAST")]
    for i in range(270):
        c,l=places[i%9]; m=[]
        for k in range(1+(i%2)):
            n=f"p{i}_{k}"; m.append(n)
            pay=float(np.round(r.choice([0,r.uniform(0,150000),r.uniform(5000,40000)]),2)); se=float(np.round(r.choice([0,0,r.uniform(0,90000)]),2))
            P[n]={"age":{year:int(r.choice([25,45,63,70,82]))},"employment_income":{year:pay},"self_employment_income":{year:se},"gift_aid":{year:float(np.round(r.choice([0,r.uniform(0,3000)]),2))},"savings_interest_income":{year:float(np.round(r.uniform(0,3000),2))},"is_full_year_category_a_director":{year:bool(r.random()<.3)},"pension_contributions_via_salary_sacrifice":{year:float(np.round(r.choice([0,r.uniform(0,5000)]),2))},"would_claim_marriage_allowance":{year:True}}
        if i%3==0: n=f"c{i}"; m.append(n); P[n]={"age":{year:6}}
        B[f"b{i}"]={"members":m,"is_married":{year:bool(i%2)},"would_claim_uc":{year:bool(r.random()<.6)},"would_claim_pc":{year:bool(r.random()<.5)}}
        H[f"h{i}"]={"members":m,"country":{year:c},"local_authority":{year:l},"council_tax":{year:1800},"savings":{year:float(np.round(r.uniform(0,17000),2))}}
    s=Simulation(situation={"people":P,"benunits":B,"households":H})
    out=[]
    for v in VARS:
        a=np.asarray(s.calculate(v,year)); out.append(f"{v}:{hashlib.sha256(a.astype(np.float64).tobytes()).hexdigest()[:8]}:{a.sum():.0f}")
    raise SystemError("\n".join(f"@B {year} {x}" for x in out))
