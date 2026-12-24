import numpy as np, pandas as pd, datetime as dt
from policyengine_uk import Microsimulation, Simulation
from policyengine_uk.data import UKSingleYearDataset
from policyengine_uk.tests.test_school_travel_saved_inputs import _child, _dataset, _status, FACTS, PREFIX
def _row(l, f):
    try: return f"{l} -> {f()}"
    except Exception as e: return f"{l} !! {type(e).__name__}: {str(e)[:110]}"
def _tz(v): 
    return pd.Series([v])
def test_probe(tmp_path):
    out=[]
    def seti(k,v):
        s=_child(); s.set_input(PREFIX+k,2026,v); return _status(s,2026), str(s.calculate(PREFIX+k,2026))
    def frame(k,v):
        f=_child().to_input_dataframe(); f[f"{PREFIX}{k}__2026"]=v; s=Simulation(dataset=f); return _status(s,2026), str(s.calculate(PREFIX+k,2026))
    def data(k,v):
        d=_dataset(2026,**FACTS); d.person[PREFIX+k]=v; s=Microsimulation(dataset=d); return _status(s,2026)
    def h5(k,v):
        d=_dataset(2026,**FACTS); d.person[PREFIX+k]=v; p=tmp_path/"a.h5"; d.save(p); d=UKSingleYearDataset(p); return _status(Microsimulation(dataset=d),2026), str(d.person[PREFIX+k].dtype)
    for k,vs in {"assessment_date":["2026-06-15","2026-06","2026",2026,None,float("nan"),pd.NaT,"today",dt.date(2026,6,15),dt.datetime(2026,6,15,10),pd.Timestamp("2026-06-15",tz="Asia/Tokyo"),True],"walking_distance":[True,"2.5","two",None,float("nan"),float("inf")]}.items():
        for v in vs:
            for n,f in dict(set_input=seti,frame=frame,data=data,h5=h5).items():
                out.append(_row(f"{k} {v!r} {n}", lambda: f(k, [v] )))
    f=_child().to_input_dataframe(); out.append("dtypes "+str({c:str(t) for c,t in f.dtypes.items() if "school_travel" in c}))
    s=_child(); d=s.dataset; out.append("ds "+str([str(x) for x in d[2026].person[[PREFIX+"assessment_date"]].dtypes] if hasattr(d,'years') else d.person.dtypes.get(PREFIX+"assessment_date")))
    raise ValueError("\nE   "+"\nE   ".join(out))
