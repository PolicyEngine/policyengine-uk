import sys
from pathlib import Path
import numpy as np
from policyengine_uk import Simulation
CH="forgoes_universal_credit_for_tax_free_childcare"
def test_ni():
    out=[]
    for pays,age,cat,care,rent,two in (([39700],6,"HIGHER",4000,0,0),([35820,23880],6,"HIGHER",4000,1,1),([24480,16320],6,"MIDDLE",4000,1,0)):
        res=[]
        for c in (False,True):
            people={f"a{i}":dict(age=39,employment_income=p,hours_worked=1900,is_parent=True,is_claimant_or_partner=True) for i,p in enumerate(pays)}
            people["k"]=dict(age=age,date_of_birth=(2021-age)*10000+505,childcare_expenses=care,is_parent=False,is_claimant_or_partner=False,dla_sc_category=cat)
            if two: people["l"]=dict(age=8,date_of_birth=20130505,childcare_expenses=3000,is_parent=False,is_claimant_or_partner=False)
            hh=dict(region="NORTHERN_IRELAND"); 
            if rent: hh.update(rent=9000,tenure_type="RENT_PRIVATELY")
            y=lambda d:{k:{2021:v} for k,v in d.items()}
            sim=Simulation(situation=dict(people={k:y(v) for k,v in people.items()},benunits=dict(b=dict(members=list(people),**{CH:{2021:c}})),households=dict(h=dict(members=list(people),**y(hh)))))
            vals={}
            for n,v in sim.tax_benefit_system.variables.items():
                if v.value_type is not float or str(v.definition_period)!="year": continue
                try: vals[n]=float(np.asarray(sim.calculate(n,2021,map_to="household"))[0])
                except Exception: pass
            res.append(vals)
        d={n:(round(a,2),round(res[1][n],2)) for n,a in res[0].items() if n in res[1] and abs(a-res[1][n])>.02}
        gov=[n for n in d if n in ("household_net_income","household_benefits","household_tax","universal_credit","tax_free_childcare") or any(w in n for w in ("rate","school","council","meal","payment","grant","benefit"))]
        out.append(f"## {pays} "+"; ".join(f"{n} {d[n][0]}/{d[n][1]}" for n in gov))
    t=" ".join(out)
    raise AssertionError("\n"+"\n".join("%%%"+t[i:i+380] for i in range(0,len(t),380)))
