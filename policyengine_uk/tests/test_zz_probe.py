import numpy as np, pandas as pd
from policyengine_uk.tests.test_school_travel_saved_inputs import _child, _status, PREFIX, CHOICES, BAD_CHOICES
def test_probe():
    out=[]
    for f in ("financial_basis","qualifying_school"):
        for v in [*BAD_CHOICES, float("inf"), None, [0], pd.Timestamp("2026-06-15")]:
            o=np.empty(1,dtype=object); o[0]=v
            for n,x in dict(list=[v],arr=np.array([v]),obj=o).items():
                s=_child()
                try: s.set_input(PREFIX+f,2026,x); out.append(f"{f} {v!r} {n} -> {_status(s,2026)}")
                except Exception as e: out.append(f"{f} {v!r} {n} !! {type(e).__name__}: {str(e)[:80]}")
    raise ValueError("\nE   "+"\nE   ".join(o for o in out if "->" in o or "TypeE" in o))
