import pytest
from policyengine_uk.tests.test_universal_credit_claim_or_tax_free_childcare import parent, child, simulate, NET, Simulation
def par(pay, age, hours): return {**parent(pay, age=age), "hours_worked": hours}
V=["council_tax_benefit","universal_credit","tax_free_childcare","council_tax_reduction","cost_of_living_means_tested_payment","warm_home_discount","scottish_child_payment","childcare_grant","national_insurance",NET]
H={"wales25":(2025,"WALES",[par(19_522,70,1900),par(15_561,55,1900),child(3,20220605,1_000,dla_sc_category="MIDDLE")]),
"wales19":(2019,"WALES",[par(17_080,35,1900),par(15_069,35,1900),child(8,20110105,6_000,dla_sc_category="MIDDLE")]),
"london21":(2021,"LONDON",[par(8_823,55,1900),par(23_115,68,1900),child(12,20090105,4_000,dla_sc_category="MIDDLE")]),
"april23":(2023,"LONDON",[par(35_625,68,1900),par(10_000,39,900),child(6,20170105,9_000,dla_sc_category="MIDDLE")]),
"ni22":(2022,"NORTHERN_IRELAND",[par(30_180,68,1900),par(9_900,39,900),child(13,20090105,16_000,dla_sc_category="MIDDLE")]),
"named22":(2022,"LONDON",[par(31_200,68,1900),par(9_000,39,900),child(13,20090105,16_000,dla_sc_category="MIDDLE")]),
"scot22":(2022,"SCOTLAND",[par(81_647,31,1900),child(4,20180105,10_000,dla_sc_category="MIDDLE"),child(9,20130105,0)]),
"wales23":(2023,"WALES",[par(95_484,27,1900),child(9,20140105,0,dla_sc_category="MIDDLE"),child(4,20190105,17_000)])}
def test_probe():
    out=[]
    for k,(y,r,p) in H.items():
        for c in (None,True,False):
            res=simulate(y,[(r,[(p,{})],{"council_tax":1_700})],V,choice=c); out.append(f"{k} {c} "+" ".join(f"{n[:18]}={float(res[n][0]):.2f}" for n in V if float(res[n][0])))
    pytest.fail("\n".join(out),pytrace=False)

