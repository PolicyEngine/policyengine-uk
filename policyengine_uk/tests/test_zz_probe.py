import pytest
from policyengine_uk.tests.test_universal_credit_claim_or_tax_free_childcare import *
def par(pay, age, hours): return {**parent(pay, age=age), "hours_worked": hours}
V=["universal_credit","tax_free_childcare","council_tax_reduction","council_tax_benefit","cost_of_living_means_tested_payment","warm_home_discount","childcare_grant",NET]
H={"wales25":(2025,"WALES",[par(19_522,70,1900),par(15_561,55,1900),child(3,20220605,1_000,dla_sc_category="MIDDLE")]),
"wales19":(2019,"WALES",[par(17_080,35,1900),par(15_069,35,1900),child(8,20110105,6_000,dla_sc_category="MIDDLE")]),
"london21":(2021,"LONDON",[par(8_823,55,1900),par(23_115,68,1900),child(12,20090105,4_000,dla_sc_category="MIDDLE")]),
"april23":(2023,"LONDON",[par(35_625,68,1900),par(10_000,39,900),child(6,20170105,9_000,dla_sc_category="MIDDLE")]),
"ni22":(2022,"NORTHERN_IRELAND",[par(30_180,68,1900),par(9_900,39,900),child(13,20090105,16_000,dla_sc_category="MIDDLE")]),
"named22":(2022,"LONDON",[par(31_200,68,1900),par(9_000,39,900),child(13,20090105,16_000,dla_sc_category="MIDDLE")])}
def test_probe():
    out=[]
    for k,(y,r,p) in H.items():
        names=[v for v in V if v in Simulation(situation={"people":{"a":{}}}).tax_benefit_system.variables]
        for c in (None,True,False):
            res=simulate(y,[(r,[(p,{})])],names,choice=c); out.append(f"{k} {c} "+" ".join(f"{n[:18]}={float(res[n][0]):.2f}" for n in names))
    pytest.fail("\n".join(out),pytrace=False)
